'use client'

import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from '@/components/ui/dialog'
import { constructEndpointUrl } from '@/lib/constructEndpointUrl'
import { useStore } from '@/store'
import { useState } from 'react'

interface IdeOption {
  id: string
  label: string
  icon: string
  description: string
}

const IDE_OPTIONS: IdeOption[] = [
  {
    id: 'vscode',
    label: 'VS Code',
    icon: '💻',
    description: 'Abrir pasta no VS Code e colar o prompt no chat Copilot'
  },
  {
    id: 'cursor',
    label: 'Cursor',
    icon: '⚡',
    description: 'Abrir pasta no Cursor e colar o prompt no chat AI'
  },
  {
    id: 'claude',
    label: 'Claude Code',
    icon: '🤖',
    description: 'Copiar prompt e abrir terminal com Claude Code'
  },
  {
    id: 'codex',
    label: 'Codex CLI',
    icon: '🧠',
    description: 'Copiar prompt e abrir terminal com Codex'
  }
]

interface IdeSelectionModalProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  exportId: string
  domain: string
}

export default function IdeSelectionModal({
  open,
  onOpenChange,
  exportId,
  domain
}: IdeSelectionModalProps) {
  const { selectedEndpoint } = useStore()
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<{
    launch_uri: string
    cli_command: string
    chat_message: string
    ide: string
  } | null>(null)

  const handleSelect = async (ide: string) => {
    setLoading(true)
    try {
      const baseUrl = constructEndpointUrl(selectedEndpoint)
      const res = await fetch(`${baseUrl}/api/ide-launch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ export_id: exportId, ide })
      })
      if (!res.ok) throw new Error('Failed to prepare IDE launch')
      const data = await res.json()
      setResult(data)

      // Copy the chat message (prompt) to clipboard
      if (data.chat_message) {
        await navigator.clipboard.writeText(data.chat_message)
      }

      // Open IDE via URI scheme if available
      if (data.launch_uri) {
        window.open(data.launch_uri, '_blank')
      }
    } catch (err) {
      console.error('IDE launch error:', err)
    } finally {
      setLoading(false)
    }
  }

  const handleClose = () => {
    setResult(null)
    onOpenChange(false)
  }

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Escolha sua IDE</DialogTitle>
          <DialogDescription>
            O prompt será copiado para o clipboard e a IDE será aberta com a
            pasta do site extraído ({domain}).
          </DialogDescription>
        </DialogHeader>

        {!result ? (
          <div className="flex flex-col gap-3 py-4">
            {IDE_OPTIONS.map((ide) => (
              <Button
                key={ide.id}
                variant="outline"
                className="flex h-auto items-start justify-start gap-3 p-4 text-left"
                onClick={() => handleSelect(ide.id)}
                disabled={loading}
              >
                <span className="text-2xl">{ide.icon}</span>
                <div className="flex flex-col">
                  <span className="font-semibold">{ide.label}</span>
                  <span className="text-muted-foreground text-xs">
                    {ide.description}
                  </span>
                </div>
              </Button>
            ))}
          </div>
        ) : (
          <div className="flex flex-col gap-4 py-4">
            <div className="rounded-md bg-green-50 p-3 text-sm text-green-800 dark:bg-green-950 dark:text-green-200">
              ✅ Prompt copiado para o clipboard!
            </div>

            {result.launch_uri ? (
              <p className="text-muted-foreground text-sm">
                A IDE deve abrir automaticamente. Se não abrir, use o comando:
              </p>
            ) : (
              <p className="text-muted-foreground text-sm">
                Execute o comando abaixo no terminal:
              </p>
            )}

            {result.cli_command && (
              <div className="bg-muted rounded-md p-3">
                <code className="text-sm">{result.cli_command}</code>
              </div>
            )}

            <p className="text-muted-foreground text-sm">
              Depois que a IDE abrir, cole o prompt (Ctrl/Cmd+V) no chat da IDE
              para gerar o design system.
            </p>

            <Button variant="outline" onClick={handleClose}>
              Fechar
            </Button>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
