/**
 * DeepGaze API layer
 * Centralizes all HTTP calls to the backend.
 * Components and composables should use this module, not axios directly.
 */
import axios from 'axios'

// Vite proxy forwards /api to http://localhost:8000
const api = axios.create({ baseURL: '/api' })

// ── Type definitions ─────────────────────────────────────────────

export interface FixationPoint {
  x: number
  y: number
}

export interface InferParams {
  model: 'I' | 'IIE' | 'III' | 'MSDB'
  device: 'cpu' | 'cuda'
  resize: number | null
  pixel_per_dva: number
  overlay_alpha?: number
  include_raw_saliency?: boolean
  fixations?: FixationPoint[]
}

export interface InferRequest extends InferParams {
  file_id: string
}

export interface BatchInferRequest extends InferParams {
  file_ids: string[]
}

export interface BatchInferResultItem {
  file_id: string
  status: 'ok' | 'error'
  error?: string
  original?: string
  saliency?: string
  saliency_raw?: string
  width?: number
  height?: number
}

export interface BatchInferResponse {
  results: BatchInferResultItem[]
  completed: number
  failed: number
  total: number
}

export interface UploadResponse {
  file_id: string
  filename: string
  width: number
  height: number
  preview: string   // data:image/png;base64,...
}

export interface InferResponse {
  original: string  // data:image/png;base64,...
  saliency: string  // data:image/png;base64,...
  saliency_raw?: string  // pure jet colormap when requested
  width: number
  height: number
}

export interface SystemInfo {
  cuda_available: boolean
  cuda_device: string | null
  python_version: string
  torch_version: string
}

export interface UploadsStatus {
  file_count: number
  total_bytes: number
  max_total_mb: number
  max_file_mb: number
  batch_max_files: number
  usage_percent: number
  upload_ttl_hours: number
  upload_cleanup_interval_seconds: number
}

export interface CleanupResponse {
  deleted_count: number
  freed_bytes: number
  remaining_count: number
  remaining_bytes: number
}

export interface DeleteUploadResponse {
  deleted: boolean
  file_id: string
}

// ── Error handling ─────────────────────────────────────────────

/** Unified backend error body shape (see backend ErrorResponse schema). */
export interface ErrorResponse {
  error: string
}

/** Extract a human-readable message from an unknown caught error. */
export function getErrorMessage(e: unknown): string {
  if (axios.isAxiosError(e)) {
    const body = e.response?.data as Partial<ErrorResponse> | undefined
    return body?.error ?? e.message
  }
  if (e instanceof Error) return e.message
  return String(e)
}

// ── API functions ─────────────────────────────────────────────

export async function getHealth(): Promise<{ status: string }> {
  const { data } = await api.get('/health')
  return data
}

export async function getSystemInfo(): Promise<SystemInfo> {
  const { data } = await api.get('/system')
  return data
}

export async function uploadImage(file: File): Promise<UploadResponse> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post<UploadResponse>('/upload', form)
  return data
}

export async function runInference(payload: InferRequest): Promise<InferResponse> {
  const { data } = await api.post<InferResponse>('/infer', payload)
  return data
}

export async function runBatchInference(payload: BatchInferRequest): Promise<BatchInferResponse> {
  const { data } = await api.post<BatchInferResponse>('/infer/batch', payload)
  return data
}

export async function getUploadsStatus(): Promise<UploadsStatus> {
  const { data } = await api.get<UploadsStatus>('/uploads/status')
  return data
}

export async function cleanupUploads(maxAgeMinutes: number): Promise<CleanupResponse> {
  const { data } = await api.post<CleanupResponse>('/uploads/cleanup', { max_age_minutes: maxAgeMinutes })
  return data
}

export async function deleteUpload(fileId: string): Promise<DeleteUploadResponse> {
  const { data } = await api.delete<DeleteUploadResponse>(`/uploads/${fileId}`)
  return data
}

export interface Stats {
  online: number
  total_visits: number
  total_analyses: number
}

export async function getStats(): Promise<Stats> {
  const { data } = await api.get<Stats>('/stats')
  return data
}

export async function recordVisit(): Promise<Stats> {
  const { data } = await api.post<Stats>('/stats/visit')
  return data
}
