import type { Metadata } from 'next';
import { Providers } from './providers';
import './globals.css';
export const metadata:Metadata={title:'BigFlix — Khám phá điện ảnh',description:'Khám phá MovieLens và đề xuất phim thời gian thực.'};
export default function RootLayout({children}:{children:React.ReactNode}) {
  return <html lang="vi"><body><Providers>{children}</Providers><footer>This product uses the TMDB API but is not endorsed or certified by TMDB.</footer></body></html>;
}
