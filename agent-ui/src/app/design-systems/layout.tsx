'use client'
import { HeroUIProvider } from '@heroui/react'

export default function DesignSystemsLayout({
  children
}: {
  children: React.ReactNode
}) {
  return (
    <HeroUIProvider>
      <div className="dark min-h-screen bg-[#111113]">{children}</div>
    </HeroUIProvider>
  )
}
