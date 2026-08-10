export interface User {
  id: string
  email: string
  full_name?: string
  is_active: boolean
  is_superuser: boolean
  role: string
  avatar_url?: string
  last_login_at?: string
  created_at: string
}

export interface Workspace {
  id: string
  name: string
  slug: string
  description?: string
  owner_id: string
  is_active: boolean
  settings?: string
  created_at: string
  updated_at: string
  member_count?: number
  user_role?: string
}

export interface WorkspaceMember {
  id: string
  user_id: string
  workspace_id: string
  role: string
  joined_at: string
  user: User
}

export interface DataConnection {
  id: string
  name: string
  description?: string
  source_type: string
  host?: string
  port?: number
  database?: string
  username?: string
  file_path?: string
  file_config?: Record<string, any>
  api_base_url?: string
  api_headers?: Record<string, any>
  api_auth?: Record<string, any>
  ssl_mode?: string
  connection_options?: Record<string, any>
  owner_id: string
  workspace_id: string
  is_active: boolean
  last_tested_at?: string
  last_test_status?: string
  last_test_error?: string
  schema_cache?: Record<string, any>
  schema_cached_at?: string
  created_at: string
  updated_at: string
}

export interface DataTable {
  id: string
  name: string
  schema_name?: string
  display_name?: string
  description?: string
  table_type?: string
  row_count?: number
  connection_id: string
  created_at: string
  updated_at: string
}

export interface DataColumn {
  id: string
  name: string
  display_name?: string
  description?: string
  data_type: string
  is_nullable: boolean
  is_primary_key: boolean
  is_foreign_key: boolean
  ordinal_position?: number
  character_maximum_length?: number
  numeric_precision?: number
  numeric_scale?: number
  default_value?: string
  sample_values?: any[]
  table_id: string
  created_at: string
  updated_at: string
}

export interface Dashboard {
  id: string
  name: string
  description?: string
  slug: string
  is_public: boolean
  is_active: boolean
  layout?: Record<string, any>
  settings?: Record<string, any>
  workspace_id: string
  owner_id: string
  created_at: string
  updated_at: string
  widget_count?: number
}

export interface Widget {
  id: string
  title?: string
  description?: string
  widget_type: string
  chart_type?: string
  x: number
  y: number
  w: number
  h: number
  min_w: number
  min_h: number
  max_w?: number
  max_h?: number
  config?: Record<string, any>
  query?: Record<string, any>
  data_connection_id?: string
  dashboard_id: string
  owner_id: string
  created_at: string
  updated_at: string
}

export interface QueryExecution {
  id: string
  query_text: string
  query_type: string
  status: string
  rows_returned?: number
  execution_time_ms?: number
  error_message?: string
  data_connection_id?: string
  user_id: string
  widget_id?: string
  cache_key?: string
  cached_at?: string
  created_at: string
  updated_at: string
}

export interface NLQueryLog {
  id: string
  question: string
  generated_sql?: string
  generated_chart_config?: Record<string, any>
  explanation?: string
  status: string
  error_message?: string
  data_connection_id: string
  user_id: string
  session_id?: string
  user_feedback?: string
  feedback_comment?: string
  created_at: string
  updated_at: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export type DataSourceType =
  | 'postgresql'
  | 'mysql'
  | 'sqlite'
  | 'snowflake'
  | 'bigquery'
  | 'redshift'
  | 'csv'
  | 'excel'
  | 'google_sheets'
  | 'rest_api'

export type WidgetType = 'chart' | 'table' | 'metric' | 'text' | 'filter' | 'image'
export type ChartType = 'line' | 'bar' | 'area' | 'pie' | 'donut' | 'scatter' | 'heatmap' | 'table' | 'metric' | 'funnel' | 'gauge'

export type ReportFrequency = 'daily' | 'weekly' | 'monthly'

export interface ScheduledReport {
  id: string
  name: string
  description?: string
  frequency: ReportFrequency
  recipients: string[]
  is_active: boolean
  last_run_at?: string
  next_run_at?: string
  dashboard_id: string
  workspace_id: string
  owner_id: string
  created_at: string
  updated_at: string
}

export interface AnomalyAlert {
  id: string
  name: string
  metric_name: string
  query: string
  threshold_stddev: number
  lookback_days: number
  recipients: string[]
  is_active: boolean
  last_checked_at?: string
  last_value?: Record<string, any>
  data_connection_id: string
  workspace_id: string
  owner_id: string
  created_at: string
  updated_at: string
}