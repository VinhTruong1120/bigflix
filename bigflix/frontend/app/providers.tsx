'use client';
import { useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ApiError } from '../lib/api';
import { ToastHost } from '../components/ToastHost';
export function Providers({children}:{children:React.ReactNode}) {
  const [client]=useState(()=>new QueryClient({defaultOptions:{queries:{retry:(count,error)=>!(error instanceof ApiError && [401,403].includes(error.status))&&count<2,refetchOnWindowFocus:false}}}));
  return <QueryClientProvider client={client}><ToastHost>{children}</ToastHost></QueryClientProvider>;
}
