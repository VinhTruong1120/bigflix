'use client';
import { createContext, useCallback, useContext, useEffect, useState, useRef } from 'react';
const ToastContext=createContext<(message:string)=>void>(()=>{});
export const useToast=()=>useContext(ToastContext);
export function ToastHost({children}:{children:React.ReactNode}) {
  const [message,setMessage]=useState('');
  const timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  const show=useCallback((text:string)=>{setMessage(text);clearTimeout(timer.current);timer.current=setTimeout(()=>setMessage(''),4500);},[]);
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  return <ToastContext.Provider value={show}>{children}<div className="toast-host" role="status" aria-live="polite">{message&&<div className="toast">{message}</div>}</div></ToastContext.Provider>;
}
