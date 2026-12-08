/** Typed client for the /api/admin endpoints (Mo Admin, Phase 4). */

export interface AdminSession {
  authenticated: boolean
  passwordConfigured: boolean
}

export interface InternetStatus {
  online: boolean
  message: string
}

export interface AdminOverview {
  totalCards: number
  cardsByType: Record<string, number>
  totalTokens: number
  installedSets: Record<string, InstalledSet>
  jobRunning: boolean
}

export interface InstalledSet {
  name: string
  releaseDate: string
  sourceVersion: string
  importedAt: string
  summary: ImportSummary
}

export interface ImportSummary {
  set?: string
  setName?: string
  cardsInSet?: number
  imagesAdded?: number
  indexEntriesAdded?: number
  tokensAdded?: number
  skipped?: number
  failedCards?: string[]
  failedTokens?: string[]
}

export interface AdminSet {
  code: string
  name: string
  releaseDate: string
  type: string
  totalSetSize: number
  installed: boolean
  importedAt?: string
}

export interface JobRecord {
  id: string
  kind: string
  setCode: string
  status: 'queued' | 'running' | 'completed' | 'failed' | 'interrupted'
  createdAt: string
  finishedAt: string | null
  error: string | null
  summary: ImportSummary
}

export interface ValidationResult {
  totalEntries: number
  missingImages: number
  sample: string[]
}

export interface WifiNetwork {
  ssid: string
  security: string
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  const data = (await res.json().catch(() => ({}))) as T & { error?: string }
  if (!res.ok) {
    throw new Error(data.error ?? `${res.status} ${res.statusText}`)
  }
  return data
}

export function getSession(): Promise<AdminSession> {
  return request<AdminSession>('/api/admin/session')
}

export function getInternetStatus(): Promise<InternetStatus> {
  return request<InternetStatus>('/api/admin/internet')
}

export function login(password: string): Promise<void> {
  return request('/api/admin/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ password }),
  })
}

export function logout(): Promise<void> {
  return request('/api/admin/logout', { method: 'POST' })
}

export function printText(text: string, landscape = false): Promise<void> {
  return request('/api/admin/print-text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, landscape }),
  })
}

export function getOverview(): Promise<AdminOverview> {
  return request<AdminOverview>('/api/admin/overview')
}

export async function getSets(): Promise<AdminSet[]> {
  const data = await request<{ sets: AdminSet[] }>('/api/admin/sets')
  return data.sets
}

export async function startImport(setCode: string): Promise<string> {
  const data = await request<{ jobId: string }>(
    `/api/admin/import/${encodeURIComponent(setCode)}`,
    { method: 'POST' },
  )
  return data.jobId
}

export async function getJobs(): Promise<{ jobs: JobRecord[]; jobRunning: boolean }> {
  return request('/api/admin/jobs')
}

export function getJob(jobId: string): Promise<JobRecord> {
  return request<JobRecord>(`/api/admin/jobs/${encodeURIComponent(jobId)}`)
}

export async function getJobLog(jobId: string): Promise<string> {
  const res = await fetch(`/api/admin/jobs/${encodeURIComponent(jobId)}/log`)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return res.text()
}

export function runValidation(): Promise<ValidationResult> {
  return request<ValidationResult>('/api/admin/validate', { method: 'POST' })
}

export async function scanWifi(): Promise<WifiNetwork[]> {
  const result = await request<{ networks: WifiNetwork[] }>('/api/admin/wifi/scan', { method: 'POST' })
  return result.networks
}

export function saveWifi(ssid: string, security: string, password: string): Promise<void> {
  return request('/api/admin/wifi', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ssid, security, password }),
  })
}
