const BASE_HISTORY_KEY = "xiaozhi_chat_history";

function normalizeEmail(email?: string | null): string {
  return (email || "").trim().toLowerCase();
}

export function getUserHistoryKey(email?: string | null): string {
  const normalized = normalizeEmail(email);
  return normalized ? `${BASE_HISTORY_KEY}:${normalized}` : BASE_HISTORY_KEY;
}

export function getStoredUserEmail(): string {
  if (typeof window === "undefined") return "";
  return normalizeEmail(localStorage.getItem("user_email"));
}

export function loadUserHistory<T>(email?: string | null): T[] {
  if (typeof window === "undefined") return [];
  const userEmail = normalizeEmail(email) || getStoredUserEmail();
  if (!userEmail) return [];

  try {
    const raw = localStorage.getItem(getUserHistoryKey(userEmail));
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

export function saveUserHistory<T>(conversations: T[], email?: string | null): void {
  if (typeof window === "undefined") return;
  const userEmail = normalizeEmail(email) || getStoredUserEmail();
  if (!userEmail) return;

  localStorage.setItem(getUserHistoryKey(userEmail), JSON.stringify(conversations));
}
