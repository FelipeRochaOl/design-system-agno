import { RunResponseContent } from '@/types/os'
import { useCallback } from 'react'

/**
 * Processes a single JSON chunk by passing it to the provided callback.
 * @param chunk - A parsed JSON object of type RunResponseContent.
 * @param onChunk - Callback to handle the chunk.
 */
function processChunk(
  chunk: RunResponseContent,
  onChunk: (chunk: RunResponseContent) => void
) {
  onChunk(chunk)
}

// TODO: Make new format the default and phase out legacy format

/**
 * Detects if the incoming data is in the legacy format (direct RunResponseContent)
 * @param data - The parsed data object
 * @returns true if it's in the legacy format, false if it's in the new format
 */
function isLegacyFormat(data: RunResponseContent): boolean {
  return (
    typeof data === 'object' &&
    data !== null &&
    'event' in data &&
    !('data' in data) &&
    typeof data.event === 'string'
  )
}

interface NewFormatData {
  event: string
  data: string | Record<string, unknown>
}

type LegacyEventFormat = RunResponseContent & { event: string }

const REASONING_EVENTS = new Set([
  'ReasoningStep',
  'TeamReasoningStep',
  'ReasoningCompleted',
  'TeamReasoningCompleted',
  'RunCompleted',
  'TeamRunCompleted'
])

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function normalizeLegacyChunk(
  chunk: LegacyEventFormat,
  eventName?: string
): LegacyEventFormat {
  const normalizedChunk = { ...chunk }
  const resolvedEventName = eventName ?? normalizedChunk.event
  const extraData = isRecord(normalizedChunk.extra_data)
    ? { ...normalizedChunk.extra_data }
    : {}

  if (
    Array.isArray((normalizedChunk as Record<string, unknown>).reasoning_steps)
  ) {
    extraData.reasoning_steps = (normalizedChunk as Record<string, unknown>)
      .reasoning_steps as unknown[]
  }

  if (
    Array.isArray(
      (normalizedChunk as Record<string, unknown>).reasoning_messages
    )
  ) {
    extraData.reasoning_messages = (normalizedChunk as Record<string, unknown>)
      .reasoning_messages as unknown[]
  }

  if (Array.isArray((normalizedChunk as Record<string, unknown>).references)) {
    extraData.references = (normalizedChunk as Record<string, unknown>)
      .references as unknown[]
  }

  if (
    resolvedEventName &&
    REASONING_EVENTS.has(resolvedEventName) &&
    !Array.isArray(extraData.reasoning_steps)
  ) {
    if (
      isRecord(normalizedChunk.content) &&
      Array.isArray(normalizedChunk.content.reasoning_steps)
    ) {
      extraData.reasoning_steps = normalizedChunk.content.reasoning_steps
    } else if (isRecord(normalizedChunk.content)) {
      const contentStep = normalizedChunk.content
      if (
        'title' in contentStep ||
        'reasoning' in contentStep ||
        'result' in contentStep
      ) {
        extraData.reasoning_steps = [contentStep]
      }
    }
  }

  if (Object.keys(extraData).length > 0) {
    normalizedChunk.extra_data = extraData
  }

  return normalizedChunk
}

function convertNewFormatToLegacy(
  newFormatData: NewFormatData
): LegacyEventFormat {
  const { event, data } = newFormatData

  // Parse the data field if it's a string
  let parsedData: Record<string, unknown>
  if (typeof data === 'string') {
    try {
      // First try to parse as JSON
      parsedData = JSON.parse(data)
    } catch {
      parsedData = {}
    }
  } else {
    parsedData = data
  }

  const { ...cleanData } = parsedData

  // Convert to legacy format by flattening the structure
  return {
    event: event,
    ...cleanData
  } as LegacyEventFormat
}
/**
 * Parses a string buffer to extract complete JSON objects.
 *
 * This function discards any extraneous data before the first '{', then
 * repeatedly finds and processes complete JSON objects.
 *
 * @param text - The accumulated string buffer.
 * @param onChunk - Callback to process each parsed JSON object.
 * @returns Remaining string that did not form a complete JSON object.
 */
/**
 * Extracts complete JSON objects from a buffer string **incrementally**.
 * - It allows partial JSON objects to accumulate across chunks.
 * - It ensures real-time streaming updates.
 */
function parseBuffer(
  buffer: string,
  onChunk: (chunk: RunResponseContent) => void
): string {
  let currentIndex = 0
  let jsonStartIndex = buffer.indexOf('{', currentIndex)

  // Process as many complete JSON objects as possible.
  while (jsonStartIndex !== -1 && jsonStartIndex < buffer.length) {
    let braceCount = 0
    let inString = false
    let escapeNext = false
    let jsonEndIndex = -1
    let i = jsonStartIndex

    // Walk through the string to find the matching closing brace.
    for (; i < buffer.length; i++) {
      const char = buffer[i]

      if (inString) {
        if (escapeNext) {
          escapeNext = false
        } else if (char === '\\') {
          escapeNext = true
        } else if (char === '"') {
          inString = false
        }
      } else {
        if (char === '"') {
          inString = true
        } else if (char === '{') {
          braceCount++
        } else if (char === '}') {
          braceCount--
          if (braceCount === 0) {
            jsonEndIndex = i
            break
          }
        }
      }
    }

    // If we found a complete JSON object, try to parse it.
    if (jsonEndIndex !== -1) {
      const jsonString = buffer.slice(jsonStartIndex, jsonEndIndex + 1)

      try {
        const parsed = JSON.parse(jsonString)

        // Check if it's in the legacy format - use as is
        if (isLegacyFormat(parsed)) {
          processChunk(parsed, onChunk)
        } else {
          // New format - convert to legacy format for compatibility
          const legacyChunk = convertNewFormatToLegacy(parsed)
          processChunk(legacyChunk, onChunk)
        }
      } catch {
        // Move past the starting brace to avoid re-parsing the same invalid JSON.
        jsonStartIndex = buffer.indexOf('{', jsonStartIndex + 1)
        continue
      }

      // Move currentIndex past the parsed JSON and trim any leading whitespace.
      currentIndex = jsonEndIndex + 1
      buffer = buffer.slice(currentIndex).trim()

      // Reset currentIndex and search for the next JSON object.
      currentIndex = 0
      jsonStartIndex = buffer.indexOf('{', currentIndex)
    } else {
      // If a complete JSON object is not found, break out and wait for more data.
      break
    }
  }

  // Return any unprocessed (partial) data.
  return buffer
}

function processParsedPayload(
  payload: unknown,
  eventName: string,
  onChunk: (chunk: RunResponseContent) => void
) {
  if (typeof payload !== 'object' || payload === null) {
    return
  }

  if (isLegacyFormat(payload as RunResponseContent)) {
    processChunk(
      normalizeLegacyChunk(payload as LegacyEventFormat, eventName),
      onChunk
    )
    return
  }

  const normalizedPayload = {
    event: eventName,
    ...(payload as Record<string, unknown>)
  }

  if (isLegacyFormat(normalizedPayload as RunResponseContent)) {
    processChunk(
      normalizeLegacyChunk(normalizedPayload as LegacyEventFormat, eventName),
      onChunk
    )
    return
  }

  processChunk(
    normalizeLegacyChunk(
      convertNewFormatToLegacy(normalizedPayload as NewFormatData),
      eventName
    ),
    onChunk
  )
}

function parseSSEBuffer(
  buffer: string,
  onChunk: (chunk: RunResponseContent) => void
): string {
  buffer = buffer.replace(/\r\n/g, '\n')
  let frameEndIndex = buffer.indexOf('\n\n')

  while (frameEndIndex !== -1) {
    const rawFrame = buffer.slice(0, frameEndIndex)
    buffer = buffer.slice(frameEndIndex + 2)

    if (!rawFrame.trim()) {
      frameEndIndex = buffer.indexOf('\n\n')
      continue
    }

    let eventName = 'message'
    const dataLines: string[] = []

    for (const line of rawFrame.split('\n')) {
      if (!line || line.startsWith(':')) {
        continue
      }

      if (line.startsWith('event:')) {
        eventName = line.slice('event:'.length).trim()
        continue
      }

      if (line.startsWith('data:')) {
        dataLines.push(line.slice('data:'.length).trimStart())
      }
    }

    const rawData = dataLines.join('\n')
    if (rawData) {
      try {
        const parsedPayload = JSON.parse(rawData)
        processParsedPayload(parsedPayload, eventName, onChunk)
      } catch {
        // Ignore malformed SSE data frames and continue the stream.
      }
    }

    frameEndIndex = buffer.indexOf('\n\n')
  }

  return buffer
}

/**
 * Custom React hook to handle streaming API responses as JSON objects.
 *
 * This hook supports two streaming formats:
 * 1. Legacy format: Direct JSON objects matching RunResponseContent interface
 * 2. New format: Event/data structure with { event: string, data: string|object }
 *
 * The hook:
 * - Accumulates partial JSON data from streaming responses.
 * - Extracts complete JSON objects and processes them via onChunk.
 * - Automatically detects new format and converts it to legacy format for compatibility.
 * - Parses stringified data field if it's a string (supports both JSON and Python dict syntax).
 * - Removes redundant event field from data object during conversion.
 * - Handles errors via onError and signals completion with onComplete.
 *
 * @returns An object containing the streamResponse function.
 */
export default function useAIResponseStream() {
  const streamResponse = useCallback(
    async (options: {
      apiUrl: string
      headers?: Record<string, string>
      requestBody: FormData | Record<string, unknown>
      onChunk: (chunk: RunResponseContent) => void
      onError: (error: Error) => void
      onComplete: () => void
    }): Promise<void> => {
      const {
        apiUrl,
        headers = {},
        requestBody,
        onChunk,
        onError,
        onComplete
      } = options

      // Buffer to accumulate partial JSON data.
      let buffer = ''

      try {
        const response = await fetch(apiUrl, {
          method: 'POST',
          headers: {
            Accept: 'text/event-stream',
            // Set content-type only for non-FormData requests.
            ...(!(requestBody instanceof FormData) && {
              'Content-Type': 'application/json'
            }),
            ...headers
          },
          body:
            requestBody instanceof FormData
              ? requestBody
              : JSON.stringify(requestBody)
        })

        if (!response.ok) {
          const errorText = await response.text()

          try {
            throw JSON.parse(errorText)
          } catch {
            throw new Error(
              errorText || `Request failed with ${response.status}`
            )
          }
        }
        if (!response.body) {
          throw new Error('No response body')
        }

        const reader = response.body.getReader()
        const decoder = new TextDecoder()
        const isSSE =
          apiUrl.includes('/sse') ||
          (response.headers
            .get('content-type')
            ?.includes('text/event-stream') ??
            false)

        // Recursively process the stream.
        const processStream = async (): Promise<void> => {
          const { done, value } = await reader.read()
          if (done) {
            // Process any final data in the buffer.
            buffer = isSSE
              ? parseSSEBuffer(buffer, onChunk)
              : parseBuffer(buffer, onChunk)
            onComplete()
            return
          }
          // Decode, sanitize, and accumulate the chunk
          buffer += decoder.decode(value, { stream: true })

          // Parse any complete frames available in the buffer.
          buffer = isSSE
            ? parseSSEBuffer(buffer, onChunk)
            : parseBuffer(buffer, onChunk)
          await processStream()
        }
        await processStream()
      } catch (error) {
        if (typeof error === 'object' && error !== null && 'detail' in error) {
          onError(new Error(String(error.detail)))
        } else {
          onError(new Error(String(error)))
        }
      }
    },
    []
  )

  return { streamResponse }
}
