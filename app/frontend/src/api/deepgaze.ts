/**
 * DeepGaze API 層
 * 統一管理所有對後端的 HTTP 呼叫。
 * 所有元件與 composable 應透過此模組與後端通訊，不應直接使用 axios。
 */
import axios from 'axios'

// Vite proxy 已將 /api 轉發至 http://localhost:8000
const api = axios.create({ baseURL: '/api' })

// ── 型別定義 ─────────────────────────────────────────────

export interface FixationPoint {
  x: number
  y: number
}

export interface InferRequest {
  file_id: string
  model: 'I' | 'IIE' | 'III' | 'MSDB'
  device: 'cpu' | 'cuda'
  resize: number | null
  pixel_per_dva: number
  fixations?: FixationPoint[]
}

export interface UploadResponse {
  file_id: string
  filename: string
  width: number
  height: number
  preview: string   // data:image/png;base64,...
  path: string
}

export interface InferResponse {
  original: string  // data:image/png;base64,...
  saliency: string  // data:image/png;base64,...
  width: number
  height: number
}

export interface SystemInfo {
  cuda_available: boolean
  cuda_device: string | null
  python_version: string
  torch_version: string
}

// ── API 函式 ─────────────────────────────────────────────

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
