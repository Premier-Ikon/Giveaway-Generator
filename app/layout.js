import { Montserrat, Newsreader } from 'next/font/google'
import './globals.css'

const display = Newsreader({
  subsets: ['latin'],
  weight: ['500', '600'],
  variable: '--font-display',
})

const brand = Montserrat({
  subsets: ['latin'],
  weight: ['600', '700'],
  variable: '--font-brand',
})

export const metadata = {
  title: 'Bluffmas Bronco Giveaway Winner',
  description: 'Drawing list and winner draw for the Bluffmas Bronco Giveaway.',
}

export default function RootLayout({ children }) {
  return (
    <html lang="en" className={`${display.variable} ${brand.variable}`}>
      <body>{children}</body>
    </html>
  )
}
