import Cookies from 'js-cookie';

export function getAuthToken(): string | undefined {
  let token = Cookies.get('auth_token');
  if (!token && typeof window !== 'undefined') {
    token = localStorage.getItem('auth_token') || undefined;
  }
  return token;
}

export function getUserEmail(): string | undefined {
  let email = Cookies.get('user_email');
  if (!email && typeof window !== 'undefined') {
    email = localStorage.getItem('user_email') || undefined;
  }
  return email;
}

export function isAuthenticated(): boolean {
  return !!getAuthToken();
}

export function clearAuth(): void {
  Cookies.remove('auth_token');
  Cookies.remove('refresh_token');
  Cookies.remove('user_email');
  if (typeof window !== 'undefined') {
    localStorage.removeItem('auth_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user_email');
  }
}

export function setAuth(token: string, email: string, refreshToken?: string): void {
  Cookies.set('auth_token', token, { expires: 1 });
  Cookies.set('user_email', email, { expires: 30 });
  if (refreshToken) {
    Cookies.set('refresh_token', refreshToken, { expires: 30 });
  }
  if (typeof window !== 'undefined') {
    localStorage.setItem('auth_token', token);
    localStorage.setItem('user_email', email);
    if (refreshToken) {
      localStorage.setItem('refresh_token', refreshToken);
    }
  }
}
