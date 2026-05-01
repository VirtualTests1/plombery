import { UseMutationOptions, UseQueryOptions } from '@tanstack/react-query'
import ky, { HTTPError, Options } from 'ky'

import { 
  LogEntry, Pipeline, PipelineRun, WhoamiResponse,
  User, Role, Permission, AuditLog, VisualPipeline,
  TokenResponse, UserLogin, UserRegister, UserPasswordUpdate,
  ValidationResult, NodeTypeInfo, CanvasNode, CanvasEdge
} from './types'
import { JSONSchema7 } from 'json-schema'

interface BaseError {
  status: number
  data: any
}

interface Error422 extends BaseError {
  status: 422
  data: {
    detail: {
      loc: string[]
      msg: string
      type: string
    }[]
  }
}

type AllErrors = Error422

class PlomberyHttpError extends Error implements BaseError {
  data: any
  status: number

  constructor(message: string, status: number, data: AllErrors) {
    super(message)
    this.data = { data, status }
    this.status = status
  }
}

const DEFAULT_BASE_URL = import.meta.env.DEV
  ? 'http://localhost:8000/api'
  : `${window.location.protocol}//${window.location.host}/api`
const BASE_URL: string = import.meta.env.VITE_API_BASE_URL || DEFAULT_BASE_URL

let authToken: string | null = null

export const setAuthToken = (token: string | null) => {
  authToken = token
}

const getAuthHeaders = (): Record<string, string> => {
  if (authToken) {
    return { Authorization: `Bearer ${authToken}` }
  }
  return {}
}

const client = ky.create({
  prefixUrl: BASE_URL,
  credentials: 'include',
  redirect: 'follow',
  hooks: {
    beforeRequest: [
      (request) => {
        const headers = getAuthHeaders()
        for (const [key, value] of Object.entries(headers)) {
          request.headers.set(key, value)
        }
      }
    ]
  }
})

export const getApiUrl = (): string => BASE_URL

const get = async <ResponseType = any>(
  url: string,
  request?: Omit<Options, 'method'>
): Promise<ResponseType> => {
  return (await client.get(url, request)).json<ResponseType>()
}

const post = async <ResponseType = any>(
  url: string,
  request?: Options
): Promise<ResponseType> => {
  try {
    return await client.post(url, request).json<ResponseType>()
  } catch (e) {
    const error = e as HTTPError

    throw new PlomberyHttpError(
      error.message,
      error.response.status,
      await error.response.json()
    )
  }
}

const put = async <ResponseType = any>(
  url: string,
  request?: Options
): Promise<ResponseType> => {
  try {
    return await client.put(url, request).json<ResponseType>()
  } catch (e) {
    const error = e as HTTPError
    throw new PlomberyHttpError(
      error.message,
      error.response.status,
      await error.response.json()
    )
  }
}

const del = async <ResponseType = any>(
  url: string,
  request?: Options
): Promise<ResponseType> => {
  try {
    return await client.delete(url, request).json<ResponseType>()
  } catch (e) {
    const error = e as HTTPError
    throw new PlomberyHttpError(
      error.message,
      error.response.status,
      await error.response.json()
    )
  }
}

export const getWebsocketUrl = () => {
  const url = new URL(BASE_URL)
  url.pathname = url.pathname.replace(/api$/, '')
  return url
}

export const getPipelineRunUrl = (pipelineId: string) =>
  `${BASE_URL}/pipelines/${pipelineId}/run`

export const getCurrentUser = async () => {
  return await get<WhoamiResponse>('auth/whoami')
}

export const logout = async () => {
  await post('auth/logout')
  setAuthToken(null)
}

export const login = async (credentials: UserLogin): Promise<TokenResponse> => {
  const response = await post<TokenResponse>('auth/local-login', {
    json: credentials
  })
  if (response.access_token) {
    setAuthToken(response.access_token)
  }
  return response
}

export const register = async (userData: UserRegister): Promise<TokenResponse> => {
  const response = await post<TokenResponse>('auth/register', {
    json: userData
  })
  if (response.access_token) {
    setAuthToken(response.access_token)
  }
  return response
}

export const refreshToken = async (refreshToken: string): Promise<TokenResponse> => {
  const response = await post<TokenResponse>('auth/refresh', {
    json: { refresh_token: refreshToken }
  })
  if (response.access_token) {
    setAuthToken(response.access_token)
  }
  return response
}

export const getAuthProviders = (): UseQueryOptions<
  { id: string; name: string; redirect_uri: string }[],
  HTTPError
> => ({
  queryKey: ['auth-providers'],
  queryFn: async () => {
    return await get('auth/providers')
  },
})

export const getCurrentUserProfile = (): UseQueryOptions<User, HTTPError> => ({
  queryKey: ['current-user'],
  queryFn: async () => {
    return await get<User>('users/me')
  },
})

export const updateCurrentUserProfile = (): UseMutationOptions<
  User,
  PlomberyHttpError,
  Partial<User>
> => ({
  async mutationFn(data) {
    return await put<User>('users/me', {
      json: data
    })
  },
})

export const updateCurrentUserPassword = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  UserPasswordUpdate
> => ({
  async mutationFn(data) {
    return await put('users/me/password', {
      json: data
    })
  },
})

export const listUsers = (
  includeInactive: boolean = false
): UseQueryOptions<User[], HTTPError> => ({
  queryKey: ['users', includeInactive],
  queryFn: async () => {
    return await get<User[]>('users/', {
      searchParams: { include_inactive: includeInactive }
    })
  },
  initialData: [],
})

export const getUser = (
  userId: number
): UseQueryOptions<User, HTTPError> => ({
  queryKey: ['user', userId],
  queryFn: async () => {
    return await get<User>(`users/${userId}`)
  },
  enabled: !!userId,
})

export const createUser = (): UseMutationOptions<
  User,
  PlomberyHttpError,
  Partial<User> & { password?: string }
> => ({
  async mutationFn(data) {
    return await post<User>('users/', {
      json: data
    })
  },
})

export const updateUser = (): UseMutationOptions<
  User,
  PlomberyHttpError,
  { userId: number; data: Partial<User> }
> => ({
  async mutationFn({ userId, data }) {
    return await put<User>(`users/${userId}`, {
      json: data
    })
  },
})

export const deleteUser = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  number
> => ({
  async mutationFn(userId) {
    return await del(`users/${userId}`)
  },
})

export const assignRoleToUser = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  { userId: number; roleId: number }
> => ({
  async mutationFn({ userId, roleId }) {
    return await post(`users/${userId}/roles/${roleId}`)
  },
})

export const removeRoleFromUser = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  { userId: number; roleId: number }
> => ({
  async mutationFn({ userId, roleId }) {
    return await del(`users/${userId}/roles/${roleId}`)
  },
})

export const listRoles = (): UseQueryOptions<Role[], HTTPError> => ({
  queryKey: ['roles'],
  queryFn: async () => {
    return await get<Role[]>('roles/')
  },
  initialData: [],
})

export const getRole = (
  roleId: number
): UseQueryOptions<Role, HTTPError> => ({
  queryKey: ['role', roleId],
  queryFn: async () => {
    return await get<Role>(`roles/${roleId}`)
  },
  enabled: !!roleId,
})

export const listPermissions = (): UseQueryOptions<Permission[], HTTPError> => ({
  queryKey: ['permissions'],
  queryFn: async () => {
    return await get<Permission[]>('roles/permissions')
  },
  initialData: [],
})

export const createRole = (): UseMutationOptions<
  Role,
  PlomberyHttpError,
  Partial<Role>
> => ({
  async mutationFn(data) {
    return await post<Role>('roles/', {
      json: data
    })
  },
})

export const updateRole = (): UseMutationOptions<
  Role,
  PlomberyHttpError,
  { roleId: number; data: Partial<Role> }
> => ({
  async mutationFn({ roleId, data }) {
    return await put<Role>(`roles/${roleId}`, {
      json: data
    })
  },
})

export const deleteRole = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  number
> => ({
  async mutationFn(roleId) {
    return await del(`roles/${roleId}`)
  },
})

export const addPermissionToRole = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  { roleId: number; permissionId: number }
> => ({
  async mutationFn({ roleId, permissionId }) {
    return await post(`roles/${roleId}/permissions/${permissionId}`)
  },
})

export const removePermissionFromRole = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  { roleId: number; permissionId: number }
> => ({
  async mutationFn({ roleId, permissionId }) {
    return await del(`roles/${roleId}/permissions/${permissionId}`)
  },
})

export const listAuditLogs = (
  filters?: { userId?: number; action?: string; resource?: string; limit?: number }
): UseQueryOptions<AuditLog[], HTTPError> => ({
  queryKey: ['audit-logs', filters],
  queryFn: async () => {
    const searchParams: Record<string, string> = {}
    if (filters?.userId) searchParams.user_id = filters.userId.toString()
    if (filters?.action) searchParams.action = filters.action
    if (filters?.resource) searchParams.resource = filters.resource
    if (filters?.limit) searchParams.limit = filters.limit.toString()

    return await get<AuditLog[]>('audit-logs/', { searchParams })
  },
  initialData: [],
})

export const getAuditLog = (
  logId: number
): UseQueryOptions<AuditLog, HTTPError> => ({
  queryKey: ['audit-log', logId],
  queryFn: async () => {
    return await get<AuditLog>(`audit-logs/${logId}`)
  },
  enabled: !!logId,
})

export const listVisualPipelines = (
  includeInactive: boolean = false
): UseQueryOptions<VisualPipeline[], HTTPError> => ({
  queryKey: ['visual-pipelines', includeInactive],
  queryFn: async () => {
    return await get<VisualPipeline[]>('visual-pipelines/', {
      searchParams: { include_inactive: includeInactive }
    })
  },
  initialData: [],
})

export const getVisualPipeline = (
  pipelineId: number
): UseQueryOptions<VisualPipeline, HTTPError> => ({
  queryKey: ['visual-pipeline', pipelineId],
  queryFn: async () => {
    return await get<VisualPipeline>(`visual-pipelines/${pipelineId}`)
  },
  enabled: !!pipelineId,
})

export const getNodeTypes = (): UseQueryOptions<NodeTypeInfo[], HTTPError> => ({
  queryKey: ['node-types'],
  queryFn: async () => {
    return await get<NodeTypeInfo[]>('visual-pipelines/node-types')
  },
  initialData: [],
})

export const createVisualPipeline = (): UseMutationOptions<
  VisualPipeline,
  PlomberyHttpError,
  Omit<VisualPipeline, 'id' | 'team_id' | 'version' | 'created_by' | 'updated_by' | 'created_at' | 'updated_at'>
> => ({
  async mutationFn(data) {
    return await post<VisualPipeline>('visual-pipelines/', {
      json: data
    })
  },
})

export const updateVisualPipeline = (): UseMutationOptions<
  VisualPipeline,
  PlomberyHttpError,
  { pipelineId: number; data: Partial<VisualPipeline> }
> => ({
  async mutationFn({ pipelineId, data }) {
    return await put<VisualPipeline>(`visual-pipelines/${pipelineId}`, {
      json: data
    })
  },
})

export const deleteVisualPipeline = (): UseMutationOptions<
  void,
  PlomberyHttpError,
  number
> => ({
  async mutationFn(pipelineId) {
    return await del(`visual-pipelines/${pipelineId}`)
  },
})

export const validateVisualPipeline = (): UseMutationOptions<
  ValidationResult,
  PlomberyHttpError,
  { nodes: CanvasNode[]; edges: CanvasEdge[] }
> => ({
  async mutationFn({ nodes, edges }) {
    return await post<ValidationResult>('visual-pipelines/validate', {
      json: { nodes, edges }
    })
  },
})

export const exportVisualPipeline = (
  pipelineId: number
): UseQueryOptions<{ filename: string; code: string }, HTTPError> => ({
  queryKey: ['export-pipeline', pipelineId],
  queryFn: async () => {
    return await get(`visual-pipelines/${pipelineId}/export/code`)
  },
  enabled: !!pipelineId,
})

export const listPipelines = (): UseQueryOptions<Pipeline[], HTTPError> => ({
  queryKey: ['pipelines'],
  queryFn: async () => {
    const pipelines = await get<Pipeline[]>('pipelines/')

    pipelines.forEach((pipeline) => {
      pipeline.triggers.forEach((trigger) => {
        if (trigger.next_fire_time) {
          trigger.next_fire_time = new Date(trigger.next_fire_time)
        }
      })
    })

    return pipelines.map(
      (pipeline) =>
        new Pipeline(
          pipeline.id,
          pipeline.name,
          pipeline.description,
          pipeline.tasks,
          pipeline.triggers
        )
    )
  },
  initialData: [],
})

export const getPipeline = (
  pipelineId: string
): UseQueryOptions<Pipeline, HTTPError> => ({
  queryKey: ['pipeline', pipelineId],
  queryFn: async () => {
    const pipeline = await get<Pipeline>(`pipelines/${pipelineId}`)

    pipeline.triggers.forEach((trigger) => {
      if (trigger.next_fire_time) {
        trigger.next_fire_time = new Date(trigger.next_fire_time)
      }
    })

    return new Pipeline(
      pipeline.id,
      pipeline.name,
      pipeline.description,
      pipeline.tasks,
      pipeline.triggers
    )
  },
  initialData: new Pipeline('', '', '', [], []),
  enabled: !!pipelineId,
})

export const getPipelineInputSchema = (
  pipelineId: string
): UseQueryOptions<JSONSchema7, HTTPError> => ({
  queryKey: ['pipeline-input', pipelineId],
  queryFn: async () => {
    return await get(`pipelines/${pipelineId}/input-schema`)
  },
})

export const listRuns = (
  pipelineId?: string,
  triggerId?: string
): UseQueryOptions<PipelineRun[], HTTPError> => ({
  queryKey: ['runs', pipelineId, triggerId],
  queryFn: async () => {
    const params = {
      pipeline_id: pipelineId ?? '',
      trigger_id: triggerId ?? '',
    }

    const runs = await get<any[]>('runs/', {
      searchParams: params,
    })

    runs.forEach((run) => {
      run.start_time = new Date(run.start_time)
    })

    return runs as PipelineRun[]
  },
  initialData: [],
})

export const getRun = (
  pipelineId: string,
  triggerId: string,
  runId: number
): UseQueryOptions<PipelineRun, HTTPError> => ({
  queryKey: ['runs', pipelineId, triggerId, runId],
  queryFn: async () => {
    const run = await get(`runs/${runId}`)
    run.start_time = new Date(run.start_time)

    return run as PipelineRun
  },
  enabled: !!(pipelineId && triggerId && runId),
})

export const getLogs = (
  runId: number
): UseQueryOptions<LogEntry[], HTTPError> => ({
  queryKey: ['logs', runId],
  queryFn: async () => {
    const rawLogs = await client.get(`runs/${runId}/logs`).text()

    if (!rawLogs) {
      return []
    }

    return rawLogs.split('\n').map((line, i) => {
      const parsed = JSON.parse(line)
      parsed.id = i
      parsed.timestamp = new Date(parsed.timestamp)
      return parsed
    })
  },
  enabled: !!runId,
  initialData: [],
})

export const getRunDataUrl = (runId: number, taskId: string) =>
  `runs/${runId}/data/${taskId}`

export const getRunData = (
  runId: number,
  taskId: string
): UseQueryOptions<any, HTTPError> => ({
  queryKey: ['getRunData', { runId, taskId }],
  queryFn: async () => {
    return await get(getRunDataUrl(runId, taskId))
  },
})

export const runPipeline = (
  pipelineId: string,
  triggerId?: string
): UseMutationOptions<
  PipelineRun,
  PlomberyHttpError,
  Record<string, any> | void
> => ({
  async mutationFn(params) {
    return await post<PipelineRun>(`pipelines/${pipelineId}/run`, {
      json: {
        trigger_id: triggerId,
        params,
        reason: 'web',
      },
    })
  },
})

export const getLatestRelease = (): UseQueryOptions<{
  tag_name: string
  prerelease: boolean
}> => ({
  queryKey: ['gh', 'latest-release'],
  queryFn: async () => {
    return await ky
      .get(
        'https://api.github.com/repos/lucafaggianelli/plombery/releases/latest'
      )
      .json<{ tag_name: string; prerelease: boolean }>()
  },
})
