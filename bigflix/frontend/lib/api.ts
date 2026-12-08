import type { Endpoints } from './types';
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000';
export const getToken = () => typeof window === 'undefined' ? null : localStorage.getItem('bigflix_token');
export function setToken(token:string|null) { if (token) localStorage.setItem('bigflix_token',token); else localStorage.removeItem('bigflix_token'); }
export class ApiError extends Error {constructor(public status:number,message:string) {super(message);}}
export const redirectToLogin = (path:string) => window.location.assign(path);
export async function api<T = unknown>(path:string, init:RequestInit = {}, redirect=redirectToLogin):Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set('Content-Type','application/json');
  const token = getToken();
  if (token) headers.set('Authorization',`Bearer ${token}`);
  const response = await fetch(`${API_BASE}${path}`,{...init,headers});
  if (response.headers.get('X-BigFlix-Mock') === 'true' && typeof window !== 'undefined') window.dispatchEvent(new Event('bigflix-mock'));
  if (response.status === 401) {setToken(null); redirect('/login'); throw new ApiError(401,'Phiên đăng nhập đã hết hạn.');}
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(response.status, typeof body.detail === 'string' ? body.detail : `Yêu cầu thất bại (${response.status})`);
  }
  return response.json() as Promise<T>;
}
export const get = <K extends keyof Endpoints>(path:K) => api<Endpoints[K]>(path);
