export type PipelineRunStatus =
  | 'pending'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'
export type LogLevel = 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR'

export interface LogEntry {
  id: number
  task: string
  level: LogLevel
  message: string
  timestamp: Date
  exc_info?: string
  loggerName: string
}

export interface Trigger {
  id: string
  name: string
  description?: string
  schedule?: string
  paused?: boolean
  params?: any
  next_fire_time?: Date
}

export interface Task {
  id: string
  name: string
  description: string
}

export class Pipeline {
  constructor(
    public id: string,
    public name: string,
    public description: string,
    public tasks: Task[],
    public triggers: Trigger[]
  ) {}

  hasTrigger(): boolean {
    return this.triggers.some((trigger) => !!trigger.schedule)
  }

  getNextFireTime(): Date | undefined {
    const sortedTriggers = this.triggers
      .filter((trigger) => !!trigger.next_fire_time)
      .sort((a, b) => a.next_fire_time!.getTime() - b.next_fire_time!.getTime())

    const earliestTrigger = sortedTriggers[0]

    if (earliestTrigger) {
      return earliestTrigger.next_fire_time
    }
  }
}

export interface TaskRun {
  duration: number
  has_output: boolean
  status: PipelineRunStatus
  task_id: string
}

export interface PipelineRun {
  id: number
  status: PipelineRunStatus
  pipeline_id: string
  trigger_id: string
  start_time: Date
  duration: number
  tasks_run: TaskRun[]
}

export interface WhoamiResponse {
  user: User | null
  is_authentication_enabled: boolean
}

export interface Team {
  id: number
  name: string
  slug: string
  description?: string
  is_active: boolean
  created_at: Date
  updated_at: Date
}

export interface User {
  id: number
  team_id?: number
  email: string
  username?: string
  name?: string
  avatar_url?: string
  provider: string
  provider_id?: string
  is_active: boolean
  is_verified: boolean
  last_login_at?: Date
  created_at: Date
  updated_at: Date
  roles?: Role[]
}

export interface Role {
  id: number
  team_id?: number
  name: string
  slug: string
  description?: string
  is_system: boolean
  created_at: Date
  updated_at: Date
  permissions?: Permission[]
}

export interface Permission {
  id: number
  name: string
  slug: string
  description?: string
  resource: string
  action: string
  created_at: Date
}

export interface AuditLog {
  id: number
  team_id?: number
  user_id?: number
  action: string
  resource: string
  resource_id?: string
  description?: string
  ip_address?: string
  user_agent?: string
  details?: Record<string, any>
  created_at: Date
  user?: User
}

export interface NodePosition {
  x: number
  y: number
}

export interface NodeData {
  label: string
  node_type: string
  config: Record<string, any>
}

export interface CanvasNode {
  id: string
  type: string
  position: NodePosition
  data: NodeData
}

export interface CanvasEdge {
  id: string
  source: string
  target: string
  source_handle?: string
  target_handle?: string
  animated: boolean
}

export interface TriggerConfig {
  id: string
  name: string
  description?: string
  schedule?: string
  paused: boolean
  params?: Record<string, any>
}

export interface VisualPipeline {
  id: number
  team_id: number
  pipeline_id: string
  name: string
  description?: string
  nodes: CanvasNode[]
  edges: CanvasEdge[]
  params_schema?: Record<string, any>
  triggers: TriggerConfig[]
  is_active: boolean
  version: number
  created_by?: number
  updated_by?: number
  created_at: Date
  updated_at: Date
}

export interface VisualPipelineCreate {
  pipeline_id: string
  name: string
  description?: string
  nodes: CanvasNode[]
  edges: CanvasEdge[]
  params_schema?: Record<string, any>
  triggers: TriggerConfig[]
  is_active?: boolean
}

export interface ValidationError {
  type: string
  message: string
  node_id?: string
  edge_id?: string
}

export interface ValidationResult {
  valid: boolean
  errors: ValidationError[]
  warnings: ValidationError[]
}

export interface NodeTypeInfo {
  type: string
  name: string
  description: string
  category: string
  icon?: string
  default_config: Record<string, any>
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: User
}

export interface UserLogin {
  email: string
  password: string
}

export interface UserRegister {
  email: string
  password: string
  name?: string
  username?: string
}

export interface UserPasswordUpdate {
  current_password?: string
  new_password: string
}
