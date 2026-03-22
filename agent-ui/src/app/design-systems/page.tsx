'use client'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from '@/components/ui/dialog'
import Icon from '@/components/ui/icon'
import {
  Button,
  Card,
  CardBody,
  CardFooter,
  Chip,
  Skeleton
} from '@heroui/react'
import Link from 'next/link'
import { useEffect, useState } from 'react'

interface ExportItem {
  id: string
  domain: string
  extracted_at: string | null
  preview_url: string | null
  site_url: string | null
  design_system_url: string | null
}

const API_URL = process.env.NEXT_PUBLIC_OS_API_URL ?? 'http://localhost:7777'

function formatDate(iso: string | null): string {
  if (!iso) return 'Data indisponível'

  const d = new Date(iso)

  if (Number.isNaN(d.getTime())) return 'Data indisponível'

  return d.toLocaleDateString('pt-BR', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}

async function deleteExport(exportId: string): Promise<void> {
  const res = await fetch(
    `${API_URL}/api/exports/${encodeURIComponent(exportId)}`,
    { method: 'DELETE' }
  )
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
}

function PreviewImage({ src, alt }: { src: string | null; alt: string }) {
  const [error, setError] = useState(false)

  if (!src || error) {
    return (
      <div className="flex h-44 w-full items-center justify-center rounded-xl bg-[#27272A]">
        <span className="text-3xl opacity-30">🌐</span>
      </div>
    )
  }

  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={`${API_URL}${src}`}
      alt={alt}
      className="h-44 w-full rounded-xl object-cover object-top"
      onError={() => setError(true)}
    />
  )
}

function DesignSystemCard({
  item,
  onDelete
}: {
  item: ExportItem
  onDelete: () => void
}) {
  const [deleting, setDeleting] = useState(false)
  const [open, setOpen] = useState(false)

  const openUrl = (path: string | null) => {
    if (!path) return
    window.open(`${API_URL}${path}`, '_blank', 'noopener,noreferrer')
  }

  const handleDelete = async (event: React.MouseEvent<HTMLButtonElement>) => {
    event.stopPropagation()
    if (!confirm(`Excluir o design system de "${item.domain}"?`)) return
    setDeleting(true)
    try {
      await deleteExport(item.id)
      onDelete()
    } catch {
      alert('Erro ao excluir. Tente novamente.')
      setDeleting(false)
    }
  }

  return (
    <>
      <Card
        className="cursor-pointer border border-white/10 bg-[#18181B] transition-colors hover:border-white/20"
        shadow="none"
        isPressable
        onPress={() => setOpen(true)}
      >
        <CardBody className="p-4">
          <div className="relative">
            <PreviewImage
              src={item.preview_url}
              alt={`Preview de ${item.domain}`}
            />
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleting}
              aria-label="Excluir design system"
              className="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-lg bg-black/60 text-zinc-400 backdrop-blur-sm transition-colors hover:bg-red-600/80 hover:text-white disabled:opacity-50"
            >
              <Icon type="trash" size="xxs" />
            </button>
          </div>
          <div className="mt-3 space-y-2">
            <h3 className="truncate font-mono text-sm font-medium uppercase text-white">
              {item.domain}
            </h3>
            <Chip
              size="sm"
              variant="flat"
              className="bg-white/5 text-xs text-zinc-400"
            >
              {formatDate(item.extracted_at)}
            </Chip>
          </div>
        </CardBody>
        <CardFooter className="px-4 pb-4 pt-0">
          <Button
            size="sm"
            className="w-full rounded-xl bg-[#FF4017] text-xs font-medium uppercase text-white hover:bg-[#FF4017]/80"
            onPress={() => setOpen(true)}
          >
            Ver Opções
          </Button>
        </CardFooter>
      </Card>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-[520px] border-white/10 bg-[#18181B] p-0 text-white">
          <div className="p-5">
            <PreviewImage
              src={item.preview_url}
              alt={`Preview de ${item.domain}`}
            />
          </div>
          <div className="px-5 pb-5">
            <DialogHeader className="space-y-3 text-left">
              <DialogTitle className="font-mono text-base uppercase tracking-[0.2em] text-white">
                {item.domain}
              </DialogTitle>
              <DialogDescription className="text-xs uppercase tracking-[0.18em] text-zinc-500">
                Extraído em {formatDate(item.extracted_at)}
              </DialogDescription>
            </DialogHeader>

            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              <Button
                size="lg"
                className="bg-white/8 hover:bg-white/14 rounded-xl text-xs font-medium uppercase text-white"
                onPress={() => openUrl(item.site_url)}
                isDisabled={!item.site_url}
              >
                Ver Site
              </Button>
              <Button
                size="lg"
                className="rounded-xl bg-[#FF4017] text-xs font-medium uppercase text-white hover:bg-[#FF4017]/80"
                onPress={() => openUrl(item.design_system_url)}
                isDisabled={!item.design_system_url}
              >
                Ver Design System
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}

function LoadingSkeleton() {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {Array.from({ length: 8 }).map((_, i) => (
        <Card
          key={i}
          className="border border-white/10 bg-[#18181B]"
          shadow="none"
        >
          <CardBody className="p-4">
            <Skeleton className="h-44 w-full rounded-xl" />
            <div className="mt-3 space-y-2">
              <Skeleton className="h-4 w-3/4 rounded-lg" />
              <Skeleton className="h-3 w-1/2 rounded-lg" />
            </div>
          </CardBody>
          <CardFooter className="px-4 pb-4 pt-0">
            <Skeleton className="h-8 w-full rounded-xl" />
          </CardFooter>
        </Card>
      ))}
    </div>
  )
}

export default function DesignSystemsPage() {
  const [items, setItems] = useState<ExportItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadItems = () => {
    setLoading(true)
    fetch(`${API_URL}/api/exports`)
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.json()
      })
      .then((data: ExportItem[]) => setItems(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadItems()
  }, [])

  return (
    <div className="min-h-screen p-8 font-mono">
      {/* Header */}
      <div className="mb-10 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="text-2xl">🎨</span>
          <div>
            <h1 className="text-xl font-medium uppercase tracking-widest text-white">
              Design Systems
            </h1>
            <p className="mt-0.5 text-xs text-zinc-500">
              Sites extraídos e design systems gerados pelo agente
            </p>
          </div>
        </div>
        <Link
          href="/"
          className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium uppercase text-zinc-400 transition-colors hover:border-white/20 hover:text-white"
        >
          ← Voltar ao Chat
        </Link>
      </div>

      {/* State: loading */}
      {loading && <LoadingSkeleton />}

      {/* State: error */}
      {!loading && error && (
        <div className="flex flex-col items-center gap-3 py-24 text-center">
          <span className="text-4xl">⚠️</span>
          <p className="text-sm text-zinc-400">
            Não foi possível conectar ao servidor AgentOS.
          </p>
          <p className="text-xs text-zinc-600">{API_URL}/api/exports</p>
        </div>
      )}

      {/* State: empty */}
      {!loading && !error && items.length === 0 && (
        <div className="flex flex-col items-center gap-3 py-24 text-center">
          <span className="text-4xl">📭</span>
          <p className="text-sm text-zinc-400">
            Nenhum design system gerado ainda.
          </p>
          <p className="text-xs text-zinc-600">
            Envie uma URL no chat para o agente extrair o site.
          </p>
        </div>
      )}

      {/* State: list */}
      {!loading && !error && items.length > 0 && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {items.map((item) => (
            <DesignSystemCard
              key={item.id}
              item={item}
              onDelete={() =>
                setItems((prev) => prev.filter((i) => i.id !== item.id))
              }
            />
          ))}
        </div>
      )}
    </div>
  )
}
