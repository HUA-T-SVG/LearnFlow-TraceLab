import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

const AUTH_KEY = 'learnflow.auth.v1'
const LAST_KEY = 'learnflow.auth.last'

export interface AuthSession {
  username: string
  displayName: string
  loginAt: string
}

export function hasSession() {
  try {
    const raw = localStorage.getItem(AUTH_KEY)
    if (!raw) return false
    const parsed = JSON.parse(raw) as AuthSession
    return Boolean(parsed && parsed.username)
  } catch {
    return false
  }
}

function loadSession(): AuthSession | null {
  try {
    const raw = localStorage.getItem(AUTH_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as AuthSession
    if (parsed && parsed.username) return parsed
  } catch { /* ignore */ }
  return null
}

export const useAuthStore = defineStore('auth', () => {
  const session = ref<AuthSession | null>(loadSession())
  const isAuthed = computed(() => Boolean(session.value))
  const user = computed(() => session.value)

  function lastUsername() {
    try {
      return localStorage.getItem(LAST_KEY) || '林知序'
    } catch {
      return '林知序'
    }
  }

  function login(username: string, password: string, remember = true) {
    const name = username.trim()
    if (name.length < 2) throw new Error('账号至少 2 个字符')
    if (password.length < 4) throw new Error('密码至少 4 位')
    const next: AuthSession = {
      username: name,
      displayName: name,
      loginAt: new Date().toISOString()
    }
    session.value = next
    localStorage.setItem(AUTH_KEY, JSON.stringify(next))
    if (remember) localStorage.setItem(LAST_KEY, name)
    else localStorage.removeItem(LAST_KEY)
    return next
  }

  function logout() {
    session.value = null
    localStorage.removeItem(AUTH_KEY)
  }

  return { session, isAuthed, user, login, logout, lastUsername }
})
