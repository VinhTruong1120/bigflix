import { expect, test, vi } from 'vitest';
import { api, setToken } from '../lib/api';
test('redirects_to_login_on_401', async () => {
  setToken('expired');
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('{"detail":"expired"}',{status:401})));
  const redirect = vi.fn();
  await expect(api('/api/me',{},redirect)).rejects.toThrow();
  expect(redirect).toHaveBeenCalledWith('/login');
  expect(localStorage.getItem('bigflix_token')).toBeNull();
  vi.unstubAllGlobals();
});
