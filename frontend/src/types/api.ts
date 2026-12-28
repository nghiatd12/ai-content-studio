export type ProjectType = 'KNOWLEDGE' | 'AI_FILM';

export type ProjectStatus =
  | 'DRAFT'
  | 'RESEARCHING'
  | 'SCRIPT_REVIEW'
  | 'SCRIPT_APPROVED'
  | 'STORYBOARD_REVIEW'
  | 'STORYBOARD_APPROVED'
  | 'VISUAL_REVIEW'
  | 'VISUAL_APPROVED'
  | 'VIDEO_GENERATION'
  | 'TAKE_REVIEW'
  | 'AUDIO_PRODUCTION'
  | 'EDITING'
  | 'FINAL_REVIEW'
  | 'COMPLETED'
  | 'FAILED'
  | 'CANCELLED'
  | 'PAUSED';

export type ContentMode =
  | 'KNOWLEDGE_BASED'
  | 'PERSONAL_EXPERIENCE'
  | 'CREATIVE_STORYTELLING';

export type AudioModeType = 'MUSIC_VIDEO' | 'NARRATION' | 'HYBRID';

export type PlatformType =
  | 'YOUTUBE'
  | 'TIKTOK'
  | 'SHORTS'
  | 'FACEBOOK_REELS'
  | 'PODCAST'
  | 'OTHER';

export type SourceType =
  | 'USER_NOTE'
  | 'USER_LINK'
  | 'USER_DOCUMENT'
  | 'MODEL_REFERENCE';

export type VerificationStatus =
  | 'VERIFIED'
  | 'NEEDS_VERIFICATION'
  | 'UNVERIFIED';

export interface ApiErrorPayload {
  code?: string;
  message?: string;
  detail?: string;
  retryable?: boolean;
}

export interface HealthProviderItem {
  provider_key: string;
  display_name: string;
  capability: string;
  implementation_status: string;
  configured: boolean;
  default_model: string | null;
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  timestamp_utc: string;
  database: { ok: boolean; detail: string };
  storage: { ok: boolean; path: string; used_bytes: number };
  ffmpeg: { available: boolean; ffmpeg_path: string | null; ffprobe_path: string | null };
  worker: {
    online: boolean;
    status: string;
    last_seen_utc: string | null;
    pid?: number;
    active_or_queued_jobs: number;
  };
  providers: HealthProviderItem[];
}

export interface ActivityItem {
  id: string;
  title: string;
  subtitle: string;
  category: string;
  status: string;
  timestamp_utc: string;
  project_id: string | null;
}

export interface DashboardSummary {
  profile_name: string;
  profile_role: string;
  total_projects: number;
  knowledge_projects: number;
  ai_film_projects: number;
  approved_scripts: number;
  active_jobs_count: number;
  completed_jobs_count: number;
  recent_projects: Array<{
    id: string;
    title: string;
    project_type: ProjectType;
    status: ProjectStatus;
    platform: PlatformType;
    aspect_ratio: string;
    target_duration_sec: number;
    category: string;
    sections_count: number;
    versions_count: number;
    updated_at: string;
  }>;
  active_jobs: Array<{
    id: string;
    project_id: string | null;
    job_type: string;
    provider: string;
    model: string | null;
    status: string;
    progress: number;
    created_at: string;
  }>;
  usage_this_month: {
    total_requests: number;
    total_tokens: number;
    total_input_tokens: number;
    total_output_tokens: number;
    total_estimated_cost_usd: number | null;
    monthly_budget_usd: number | null;
    by_capability: Array<{
      capability: string;
      requests: number;
      total_tokens: number;
      estimated_cost_usd: number | null;
    }>;
  };
  recent_activities: ActivityItem[];
  gemini_configured: boolean;
  gemini_model: string | null;
  ffmpeg_available: boolean;
}

export interface CreativeBrief {
  id: string;
  project_id: string;
  topic: string;
  category: string;
  target_audience: string;
  tone: string;
  content_mode: ContentMode;
  narration_style: string;
  visual_style: string;
  additional_instructions: string | null;
  updated_at: string;
}

export interface ResearchSource {
  id: string;
  project_id: string;
  title: string;
  url: string | null;
  publisher: string | null;
  excerpt: string | null;
  source_type: SourceType;
  verification_status: VerificationStatus;
  created_at: string;
}

export interface ApprovalRecord {
  id: string;
  project_id: string;
  target_type: string;
  target_id: string;
  state: string;
  user_note: string | null;
  created_at: string;
}

export interface ProjectListItem {
  id: string;
  title: string;
  project_type: ProjectType;
  status: ProjectStatus;
  description: string | null;
  platform: PlatformType;
  aspect_ratio: string;
  target_duration_sec: number;
  language: string;
  audio_mode?: AudioModeType;
  created_at: string;
  updated_at: string;
  topic: string;
  category: string;
  content_mode: ContentMode;
  script_approval_status: string;
  script_versions_count: number;
  word_count: number;
  sections_count: number;
}

export interface ProjectDetail {
  id: string;
  title: string;
  project_type: ProjectType;
  status: ProjectStatus;
  description: string | null;
  platform: PlatformType;
  aspect_ratio: string;
  target_duration_sec: number;
  language: string;
  audio_mode?: AudioModeType;
  created_at: string;
  updated_at: string;
  brief: CreativeBrief | null;
  sources: ResearchSource[];
  script_approval_status: string;
  current_version_no: number | null;
  approvals: ApprovalRecord[];
  recent_jobs: Array<{
    id: string;
    job_type: string;
    provider: string;
    model: string | null;
    status: string;
    progress: number;
    error_code: string | null;
    error_message: string | null;
    actual_usage_json: Record<string, unknown> | null;
    created_at: string;
    completed_at: string | null;
  }>;
}

export interface ScriptSection {
  section_id: string;
  label: string;
  section_type: string;
  time_range: string;
  narration_text: string;
  visual_suggestion: string;
}

export interface FactCheckWarning {
  claim: string;
  reason: string;
  verification_status: string;
  suggested_check: string;
}

export interface ContentBriefOutput {
  summary?: string;
  main_message?: string;
  target_audience_fit?: string;
  hook?: string;
  outline?: string[];
  cta?: string;
  key_takeaways?: string[];
  suggested_title?: string;
  grounding_limitation_note?: string;
  research_notes?: Array<{
    title: string;
    source_kind: string;
    note: string;
  }>;
}

export interface ScriptVersion {
  id: string;
  script_id: string;
  version_no: number;
  title: string;
  content_brief_json: ContentBriefOutput;
  structured_sections_json: ScriptSection[];
  full_text: string;
  fact_check_warnings_json: FactCheckWarning[];
  generation_metadata_json: Record<string, unknown>;
  change_summary: string | null;
  created_at: string;
  word_count: number;
}

export interface ScriptData {
  id: string;
  project_id: string;
  current_version_id: string | null;
  approval_status: string;
  updated_at: string;
  current_version: ScriptVersion | null;
  versions: ScriptVersion[];
}

export interface GenerateScriptResult {
  script: ScriptData;
  job_id: string;
  provider: string;
  model: string;
  usage: {
    input_tokens?: number | null;
    output_tokens?: number | null;
    total_tokens?: number | null;
  } | null;
  project_status: ProjectStatus;
}

export interface RewriteSectionResult {
  script: ScriptData;
  updated_section_id: string;
  change_note: string;
  job_id: string;
  provider: string;
  model: string;
  usage: Record<string, unknown> | null;
}

export interface ProviderConfig {
  id: string;
  provider_key: string;
  display_name: string;
  capability: string;
  implementation_status: string;
  enabled: boolean;
  configured: boolean;
  masked_credential: string | null;
  credential_env_var: string | null;
  default_model: string | null;
  region: string | null;
  endpoint: string | null;
  extra_config_json: Record<string, string>;
  last_test_status: string | null;
  last_test_latency_ms: number | null;
  last_test_message: string | null;
  last_tested_at: string | null;
  updated_at: string;
}

export interface ProviderTestResult {
  provider_key: string;
  ok: boolean;
  status: string;
  latency_ms: number | null;
  message: string;
  available_models: string[];
  tested_at: string;
}

export interface GenerationJob {
  id: string;
  project_id: string | null;
  job_type: string;
  provider: string;
  model: string | null;
  input_json: Record<string, unknown>;
  output_json: Record<string, unknown> | null;
  status: string;
  progress: number;
  provider_task_id: string | null;
  retry_count: number;
  error_code: string | null;
  error_message: string | null;
  cost_estimate_usd: number | null;
  actual_usage_json: Record<string, unknown> | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  events: Array<{
    id: string;
    job_id: string;
    event_type: string;
    message: string;
    payload_json: Record<string, unknown> | null;
    created_at: string;
  }>;
}

export interface UsageSummary {
  total_requests: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tokens: number;
  total_estimated_cost_usd: number | null;
  monthly_budget_usd: number | null;
  budget_warning_percent: number;
  api_billing_requests?: number;
  subscription_requests?: number;
  external_paid_requests?: number;
  by_billing_source?: Array<{
    billing_source: string;
    label: string;
    requests: number;
    total_tokens: number;
    api_cost_usd: number | null;
    note: string;
  }>;
  by_provider: Array<{
    provider: string;
    requests: number;
    total_tokens: number;
    estimated_cost_usd: number | null;
  }>;
  by_capability: Array<{
    capability: string;
    requests: number;
    total_tokens: number;
    estimated_cost_usd: number | null;
  }>;
  by_project: Array<{
    project_id: string | null;
    project_title: string;
    requests: number;
    total_tokens: number;
    estimated_cost_usd: number | null;
  }>;
  pricing_note: string;
}

export interface UsageLedgerItem {
  id: string;
  job_id: string | null;
  project_id: string | null;
  project_title: string | null;
  provider: string;
  model: string;
  capability: string;
  input_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
  estimated_cost_usd: number | null;
  actual_cost_usd: number | null;
  currency: string;
  price_source: string;
  billing_source?: string;
  recorded_at: string;
}

export interface AppSettingsPayload {
  creator_name: string;
  creator_role: string;
  workspace_name: string;
  ui_language: string;
  timezone: string;
  default_platform: string;
  default_aspect_ratio: string;
  default_resolution: string;
  default_fps: number;
  monthly_budget_usd: number | null;
  budget_warning_percent: number;
  max_takes_per_scene: number;
  max_retries: number;
  prefer_google_flow_subscription?: boolean;
  enable_paid_video_api?: boolean;
}

export interface AppSettingsResponse {
  settings: AppSettingsPayload;
  runtime_info: {
    app_version: string;
    database_url_redacted: string;
    storage_root: string;
    storage_used_bytes: number;
    ffmpeg: { available: boolean; ffmpeg_path: string | null; ffprobe_path: string | null };
    gemini_configured: boolean;
    env_file_hint: string;
  };
}

// ---------- M2: Video Reference Lab ----------

export type ConfidenceLabel = 'OBSERVED' | 'INFERRED' | 'UNKNOWN';

export interface KeyframeItem {
  id: string;
  reference_video_id: string;
  timestamp_ms: number;
  scene_score: number | null;
  asset_id: string;
  image_url: string;
  created_at: string;
}

export interface TranscriptSegmentItem {
  id: string;
  segment_index: number;
  start_ms: number;
  end_ms: number;
  text: string;
  speaker: string | null;
}

export interface VideoTranscriptData {
  id: string;
  reference_video_id: string;
  language: string;
  full_text: string;
  provider: string;
  status: string;
  segments: TranscriptSegmentItem[];
  updated_at: string;
}

export interface VideoAnalysisSegmentItem {
  id: string;
  segment_index: number;
  start_ms: number;
  end_ms: number;
  title: string;
  segment_role: string;
  transcript_excerpt: string;
  visual_summary: string;
  camera_angle: string;
  camera_movement: string;
  editing_technique: string;
  audio_notes: string;
  creative_lesson: string;
  confidence: ConfidenceLabel | string;
  keyframe_id: string | null;
  keyframe_url: string | null;
  evidence_json: Record<string, unknown>;
}

export interface CreativeInsightItem {
  id: string;
  analysis_id: string;
  reference_video_id: string;
  category: string;
  title: string;
  finding: string;
  lesson: string;
  insight_type: ConfidenceLabel | string;
  confidence_note: string | null;
  start_ms: number | null;
  end_ms: number | null;
  keyframe_id: string | null;
  keyframe_url: string | null;
  prompt_fragment: string | null;
  selected_for_kb: boolean;
  approved_at: string | null;
  created_at: string;
}

export interface VideoAnalysisReportData {
  id: string;
  reference_video_id: string;
  job_id: string | null;
  provider: string;
  model: string;
  analysis_version: number;
  enabled_modules_json: Record<string, boolean>;
  report_json: {
    overview?: string;
    hook_analysis?: string;
    story_structure?: string;
    visual_style_analysis?: string;
    camera_analysis?: string;
    editing_rhythm_analysis?: string;
    audio_analysis?: string;
    subtitles_analysis?: string;
    cta_analysis?: string;
    strengths?: string[];
    weaknesses?: string[];
    uncertainty_notes?: string[];
    style_dna?: {
      effective_hook?: string;
      storytelling_pattern?: string;
      visual_style?: string;
      editing_style?: string;
      audio_signature?: string;
      key_techniques?: string[];
    };
    timestamp_tolerance_ms?: number;
    analysis_mode?: string;
  };
  overall_confidence_label: ConfidenceLabel | string;
  status: string;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  segments: VideoAnalysisSegmentItem[];
  insights: CreativeInsightItem[];
}

export interface ReferenceVideoListItem {
  id: string;
  platform: string;
  source_url: string | null;
  title: string;
  creator_name: string | null;
  ingest_status: string;
  duration_ms: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  has_local_media: boolean;
  thumbnail_url: string | null;
  keyframes_count: number;
  insights_count: number;
  selected_insights_count: number;
  latest_analysis_id: string | null;
  latest_job_status: string | null;
  latest_job_progress: number | null;
  created_at: string;
  updated_at: string;
}

export interface ReferenceVideoDetail {
  id: string;
  platform: string;
  source_url: string | null;
  external_id: string | null;
  title: string;
  creator_name: string | null;
  description: string | null;
  embed_html: string | null;
  thumbnail_url: string | null;
  media_url: string | null;
  audio_url: string | null;
  has_local_media: boolean;
  duration_ms: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  video_codec: string | null;
  audio_codec: string | null;
  has_audio: boolean;
  rights_note: string | null;
  ingest_status: string;
  analysis_modules_json: Record<string, boolean>;
  error_message: string | null;
  keyframes: KeyframeItem[];
  transcript: VideoTranscriptData | null;
  latest_analysis: VideoAnalysisReportData | null;
  latest_job: {
    id: string;
    status: string;
    progress: number;
    error_code: string | null;
    error_message: string | null;
    model: string | null;
    created_at: string;
    updated_at: string;
  } | null;
  created_at: string;
  updated_at: string;
}

// ---------- M3: Creative Knowledge Base ----------

export interface KnowledgeCategoryOption {
  slug: string;
  label: string;
}

export interface CreativeTechniqueItem {
  id: string;
  name: string;
  category: string;
  category_label: string;
  explanation: string;
  when_to_use: string;
  do_notes: string;
  dont_notes: string;
  camera_technique: string;
  shot_composition: string;
  camera_movement: string;
  lighting: string;
  color_grading: string;
  editing_rhythm: string;
  transition_technique: string;
  storytelling_pattern: string;
  audio_pattern: string;
  subtitle_treatment: string;
  prompt_fragment: string;
  tags: string[];
  user_notes: string;
  user_rating: number;
  is_archived: boolean;
  source_reference_video_id: string | null;
  source_video_title: string | null;
  source_video_platform: string | null;
  source_analysis_id: string | null;
  source_insight_id: string | null;
  evidence_start_ms: number | null;
  evidence_end_ms: number | null;
  evidence_keyframe_id: string | null;
  evidence_keyframe_url: string | null;
  provenance_json: Record<string, unknown>;
  collection_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface StyleSourceItem {
  id: string;
  reference_video_id: string;
  title: string;
  platform: string;
  duration_ms: number | null;
  thumbnail_url: string | null;
  source_role: string;
  notes: string;
  created_at: string;
}

export interface StyleCollectionListItem {
  id: string;
  name: string;
  summary: string;
  category: string;
  category_label: string;
  cover_url: string | null;
  tags: string[];
  user_notes: string;
  user_rating: number;
  usage_count: number;
  is_archived: boolean;
  techniques_count: number;
  sources_count: number;
  created_at: string;
  updated_at: string;
}

export interface StyleCollectionDetail {
  id: string;
  name: string;
  summary: string;
  category: string;
  category_label: string;
  cover_url: string | null;
  tags: string[];
  user_notes: string;
  user_rating: number;
  usage_count: number;
  is_archived: boolean;
  techniques: CreativeTechniqueItem[];
  sources: StyleSourceItem[];
  dna_sections: {
    editing?: string[];
    camera?: string[];
    lighting?: string[];
    color_grading?: string[];
    audio?: string[];
    storytelling?: string[];
  };
  prompt_templates: Array<{
    technique_id: string;
    title: string;
    category_label: string;
    prompt_fragment: string;
  }>;
  example_scenes: Array<{
    technique_id: string;
    title: string;
    summary: string;
    keyframe_url: string | null;
    start_ms: number | null;
    end_ms: number | null;
    source_reference_video_id: string | null;
    source_video_title: string | null;
  }>;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeSearchResult {
  query: string;
  engine: string;
  styles: StyleCollectionListItem[];
  techniques: CreativeTechniqueItem[];
}

// ---------- M4: Create Content from Learned Knowledge ----------

export type ApplicationMode =
  | 'CAMERA'
  | 'EDITING'
  | 'VISUAL'
  | 'STORYTELLING'
  | 'AUDIO'
  | 'COMBINED';

export interface RetrievedTechniqueContext {
  technique_id: string;
  name: string;
  category: string;
  category_label: string;
  explanation: string;
  when_to_use: string;
  do_notes: string;
  dont_notes: string;
  craft_summary: string;
  prompt_fragment: string;
  retrieval_source: 'USER_SELECTED_STYLE' | 'USER_SELECTED_TECHNIQUE' | 'FTS5_TOPIC_MATCH';
  relevance_score: number;
  style_ids: string[];
  style_names: string[];
  source_reference_video_id: string | null;
  source_video_title: string | null;
  evidence_start_ms: number | null;
  evidence_end_ms: number | null;
}

export interface RetrievePreviewData {
  application_mode: ApplicationMode;
  application_mode_label: string;
  selected_styles_count: number;
  total_retrieved_techniques: number;
  fts5_suggested_count: number;
  source_videos_count: number;
  techniques: RetrievedTechniqueContext[];
}

export interface ContentStyleApplicationItem {
  id: string;
  project_id: string;
  script_version_id: string | null;
  collection_id: string | null;
  technique_id: string | null;
  application_mode: string;
  technique_name: string;
  style_name: string | null;
  source_video_title: string | null;
  applied_to_section: string;
  how_applied: string;
  evidence_timestamp_ms: number | null;
  created_at: string;
}

export interface StoryboardProposalItem {
  scene_no: number;
  title: string;
  section_id: string;
  duration_sec: number;
  shot_type: string;
  camera_movement: string;
  lighting_color: string;
  editing_note: string;
  applied_techniques: string[];
  visual_prompt_idea: string;
}

export interface OriginalityCheckData {
  strictness: string;
  checked_source_transcripts: number;
  max_source_overlap_percent: number;
  passed: boolean;
  warnings: string[];
  summary: string;
}

export interface ApplyKnowledgeResult {
  project_id: string;
  project_title: string;
  project_status: ProjectStatus;
  application_mode: ApplicationMode;
  application_mode_label: string;
  script: ScriptData;
  storyboard_proposals: StoryboardProposalItem[];
  applications: ContentStyleApplicationItem[];
  retrieved_techniques: RetrievedTechniqueContext[];
  originality_check: OriginalityCheckData;
  originality_statement: string;
  job_id: string;
  provider: string;
  model: string;
  usage: {
    input_tokens?: number | null;
    output_tokens?: number | null;
    total_tokens?: number | null;
  } | null;
}

// ---------- M5: Storyboard Studio & Visual Studio ----------

export type BibleType = 'CHARACTER' | 'LOCATION' | 'VISUAL';
export type SceneApprovalStatus = 'DRAFT' | 'APPROVED';
export type VisualCandidateStatus = 'CANDIDATE' | 'SELECTED' | 'REJECTED';

export interface SceneItem {
  id: string;
  storyboard_id: string;
  project_id: string;
  scene_order: number;
  scene_code: string;
  start_sec: number;
  end_sec: number;
  title: string;
  duration_sec: number;
  narration_text: string;
  visual_description: string;
  shot_type: string;
  camera_angle: string;
  camera_movement: string;
  subject_movement: string;
  lighting: string;
  composition: string;
  mood: string;
  image_prompt: string;
  video_prompt: string;
  approval_status: SceneApprovalStatus | string;
  selected_image_asset_id: string | null;
  selected_image_url: string | null;
  candidates_count: number;
  created_at: string;
  updated_at: string;
}

export interface StoryboardVersionItem {
  id: string;
  version_no: number;
  change_summary: string | null;
  scenes_count: number;
  generation_metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface ProjectBibleItem {
  id: string;
  project_id: string;
  bible_type: BibleType | string;
  name: string;
  description: string;
  attributes_json: Record<string, unknown>;
  reference_asset_id: string | null;
  reference_image_url: string | null;
  locked: boolean;
  created_at: string;
  updated_at: string;
}

export interface StoryboardDetail {
  id: string;
  project_id: string;
  project_title: string;
  project_status: ProjectStatus;
  project_aspect_ratio: string;
  has_script: boolean;
  script_approval_status: string | null;
  current_version_no: number;
  approval_status: string;
  total_duration_sec: number;
  approved_scenes_count: number;
  scenes: SceneItem[];
  versions: StoryboardVersionItem[];
  bibles: ProjectBibleItem[];
  updated_at: string;
}

export interface VisualReferenceAssetItem {
  asset_id: string;
  label: string;
  original_filename: string | null;
  mime_type: string;
  width: number | null;
  height: number | null;
  size_bytes: number;
  url: string;
  source_kind: 'PROJECT_REFERENCE' | 'BIBLE_REFERENCE' | string;
  bible_id: string | null;
  bible_type: string | null;
  created_at: string;
}

export interface VisualCandidateItem {
  id: string;
  project_id: string;
  scene_id: string | null;
  scene_title: string | null;
  scene_code: string | null;
  bible_id: string | null;
  job_id: string | null;
  asset_id: string;
  asset_url: string;
  width: number | null;
  height: number | null;
  mime_type: string;
  size_bytes: number;
  provider: string;
  model: string;
  prompt: string;
  parameters_json: Record<string, unknown>;
  reference_asset_ids: string[];
  status: VisualCandidateStatus | string;
  is_favorite: boolean;
  created_at: string;
}

export interface VisualGenerationBatchResult {
  job_id: string;
  provider: string;
  model: string;
  candidates: VisualCandidateItem[];
  usage: Record<string, unknown>;
}

export interface VisualWorkspaceData {
  project_id: string;
  project_title: string;
  project_status: ProjectStatus;
  project_aspect_ratio: string;
  provider_configured: boolean;
  provider_key: string;
  provider_model: string;
  pricing_notice: string;
  scenes: SceneItem[];
  bibles: ProjectBibleItem[];
  reference_assets: VisualReferenceAssetItem[];
  candidates: VisualCandidateItem[];
}

// ---------- M6: Video Generation & Flow Handoff ----------

export interface VideoCapabilitySpec {
  provider_key: string;
  display_name: string;
  configured: boolean;
  default_model: string;
  supported_aspect_ratios: string[];
  supported_durations_sec: number[];
  supported_resolutions: string[];
  supports_image_to_video: boolean;
  supports_negative_prompt: boolean;
  supports_camera_control: boolean;
  supports_character_lock: boolean;
  max_takes_per_request: number;
  notes: string;
}

export interface VideoPreflightData {
  can_generate: boolean;
  provider_configured: boolean;
  active_inflight_jobs: number;
  monthly_budget_usd: number | null;
  month_requests_count: number;
  pricing_notice: string;
  warnings: string[];
}

export interface VideoTakeItem {
  id: string;
  project_id: string;
  scene_id: string;
  scene_code: string | null;
  scene_title: string | null;
  job_id: string | null;
  take_no: number;
  provider: string;
  model: string;
  provider_task_id: string | null;
  prompt: string;
  parameters_json: Record<string, unknown>;
  asset_id: string | null;
  video_url: string | null;
  thumbnail_url: string | null;
  duration_ms: number | null;
  width: number | null;
  height: number | null;
  fps: number | null;
  status: string;
  is_favorite: boolean;
  approval_locked?: boolean;
  billing_source?: string;
  reference_asset_ids?: string[];
  error_message: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface FlowHandoffExportData {
  project_id: string;
  scene_id: string;
  scene_code: string;
  bundle_asset_id: string;
  download_url: string;
  filename: string;
  included_reference_images: number;
  prompt_text: string;
  instructions: string[];
}

export interface VideoSceneSummary {
  id: string;
  scene_order: number;
  scene_code: string;
  title: string;
  duration_sec: number;
  narration_text: string;
  video_prompt: string;
  image_prompt: string;
  selected_image_asset_id: string | null;
  selected_image_url: string | null;
  selected_take_id: string | null;
  takes_count: number;
}

export interface VideoWorkspaceData {
  project_id: string;
  project_title: string;
  project_status: ProjectStatus;
  project_aspect_ratio: string;
  capabilities: VideoCapabilitySpec[];
  preflight: VideoPreflightData;
  scenes: VideoSceneSummary[];
  takes: VideoTakeItem[];
}

// ---------- M7: Audio, Subtitles & FFmpeg Render ----------

export interface TTSVoiceOption {
  voice_id: string;
  label: string;
  style_note: string;
  language_support: string;
}

export interface AudioTrackItem {
  id: string;
  project_id: string;
  scene_id: string | null;
  scene_code: string | null;
  track_type: string;
  title: string;
  speaker_name: string | null;
  voice_id: string | null;
  provider: string;
  model: string | null;
  transcript_text: string;
  asset_id: string | null;
  audio_url: string | null;
  duration_ms: number | null;
  volume_db: number;
  start_offset_ms: number;
  ducking_enabled: boolean;
  rights_note: string | null;
  status: string;
  created_at: string;
}

export interface SubtitleTrackData {
  id: string;
  project_id: string;
  language: string;
  format: string;
  content_text: string;
  asset_id: string | null;
  download_url: string | null;
  burn_in: boolean;
  updated_at: string;
}

export interface RenderPresetItem {
  preset_key: string;
  label: string;
  aspect_ratio: string;
  width: number;
  height: number;
  fps: number;
  note: string;
}

export interface RenderEstimateData {
  scenes_count: number;
  estimated_duration_sec: number;
  source_max_resolution: string;
  will_upscale: boolean;
  upscale_warning: string | null;
  estimated_size_mb: number;
  ffmpeg_available: boolean;
  voice_tracks_count: number;
  music_tracks_count: number;
  has_subtitles: boolean;
}

export interface RenderOutputItem {
  id: string;
  project_id: string;
  project_title: string | null;
  project_type: string | null;
  job_id: string | null;
  title: string;
  preset: string;
  aspect_ratio: string;
  target_width: number;
  target_height: number;
  fps: number;
  source_max_resolution: string | null;
  upscaled: boolean;
  burn_subtitles: boolean;
  audio_ducking: boolean;
  transition_type: string;
  asset_id: string | null;
  video_url: string | null;
  thumbnail_url: string | null;
  duration_ms: number | null;
  size_bytes: number;
  video_codec: string | null;
  audio_codec: string | null;
  has_audio: boolean;
  render_engine?: 'FFMPEG' | 'REMOTION';
  production_mode?: string;
  ffmpeg_log: string;
  status: string;
  created_at: string;
}

export interface AudioRenderWorkspaceData {
  project_id: string;
  project_title: string;
  project_status: ProjectStatus;
  project_aspect_ratio: string;
  tts_configured: boolean;
  tts_model: string;
  ffmpeg_available: boolean;
  voices: TTSVoiceOption[];
  presets: RenderPresetItem[];
  tracks: AudioTrackItem[];
  subtitle: SubtitleTrackData | null;
  renders: RenderOutputItem[];
}

// ---------- M8: AI Film Studio ----------

export interface FilmActItem {
  act_no: number;
  title: string;
  summary: string;
}

export interface FilmStoryBibleData {
  id: string;
  project_id: string;
  genre: string;
  logline: string;
  premise: string;
  theme: string;
  world_setting: string;
  plot_summary: string;
  acts_json: FilmActItem[];
  ending_notes: string;
  aspect_ratio_style: string;
  director_notes: string;
  approval_status: string;
  updated_at: string;
}

export type HorrorStoryRightsStatus =
  | 'ORIGINAL'
  | 'PUBLIC_DOMAIN'
  | 'LICENSED'
  | 'PERMISSION_GRANTED'
  | 'UNKNOWN';
export type HorrorStoryVersionKind = 'SOURCE_STORY' | 'ANALYSIS' | 'ADAPTATION' | 'SCREENPLAY';

export interface HorrorStoryVersionItem {
  id: string;
  story_id: string;
  version_no: number;
  version_kind: HorrorStoryVersionKind;
  based_on_version_id: string | null;
  source_version_no: number;
  title: string;
  content_text: string;
  structured_json: Record<string, unknown>;
  engine: string;
  ai_generated: boolean;
  approval_status: string;
  change_summary: string;
  approval_note: string;
  approved_at: string | null;
  created_at: string;
}

export interface HorrorStoryItem {
  id: string;
  project_id: string;
  title: string;
  author: string;
  source_name: string;
  source_url: string | null;
  source_filename: string | null;
  source_sha256: string;
  rights_status: HorrorStoryRightsStatus;
  permission_notes: string;
  genre: string;
  expected_duration_sec: number;
  publication_rights_cleared: boolean;
  publication_rights_confirmed_at: string | null;
  publication_rights_confirmation_note: string;
  versions: HorrorStoryVersionItem[];
  created_at: string;
  updated_at: string;
}

export interface HorrorStoryListData {
  items: HorrorStoryItem[];
  total: number;
}

export interface HorrorStoryAnalysisData {
  story_id: string;
  version: HorrorStoryVersionItem;
  engine: 'LOCAL_KEYWORD_RULES';
  ai_generated: false;
  analysis: {
    method: string;
    human_review_required: boolean;
    source_paragraph_count: number;
    source_word_count: number;
    heuristic_signals: Array<{
      paragraph_no: number;
      text_excerpt: string;
      matched_terms: Record<string, string[]>;
    }>;
    entities: Record<string, unknown>;
    story_structure: Record<string, unknown>;
    folklore_claims: unknown[];
    review_note: string;
  };
}

export interface ContinuityIssueItem {
  id: string;
  project_id: string;
  scene_id: string | null;
  scene_code: string | null;
  category: string;
  severity: string;
  title: string;
  description: string;
  suggested_fix: string;
  resolved: boolean;
  created_at: string;
}

export interface FilmWorkspaceData {
  project_id: string;
  project_title: string;
  project_status: ProjectStatus;
  aspect_ratio: string;
  target_duration_sec: number;
  story_bible: FilmStoryBibleData;
  characters: Array<{
    id: string;
    name: string;
    description: string;
    attributes_json: Record<string, unknown>;
    reference_image_url: string | null;
    locked: boolean;
  }>;
  locations: Array<{
    id: string;
    name: string;
    description: string;
    attributes_json: Record<string, unknown>;
    reference_image_url: string | null;
    locked: boolean;
  }>;
  visual_bibles: Array<{
    id: string;
    name: string;
    description: string;
    attributes_json: Record<string, unknown>;
    reference_image_url: string | null;
    locked: boolean;
  }>;
  scenes: Array<{
    id: string;
    scene_order: number;
    scene_code: string;
    start_sec: number;
    end_sec: number;
    title: string;
    duration_sec: number;
    narration_text: string;
    visual_description: string;
    shot_type: string;
    camera_angle: string;
    camera_movement: string;
    lighting: string;
    mood: string;
    image_prompt: string;
    video_prompt: string;
    approval_status: string;
    selected_image_url: string | null;
  }>;
  continuity_issues: ContinuityIssueItem[];
  renders_count: number;
}

// ---------- M9: Backup, Cleanup & Diagnostics ----------

export interface BackupInfoItem {
  filename: string;
  size_bytes: number;
  created_at: string;
  files_count: number | null;
  verified: boolean | null;
  manifest_summary: Record<string, unknown>;
}

export interface BackupVerifyData {
  filename: string;
  ok: boolean;
  checked_files: number;
  mismatched_files: string[];
  message: string;
}

export interface BackupRestoreData {
  ok: boolean;
  filename: string;
  restored_files: number;
  message: string;
}

export interface TempCleanupData {
  removed_files: number;
  reclaimed_bytes: number;
  message: string;
}

export interface DiagnosticsData {
  generated_at_utc: string;
  os_platform: string;
  python_version: string;
  app_version: string;
  database_status: Record<string, unknown>;
  storage_status: Record<string, unknown>;
  ffmpeg_status: Record<string, unknown>;
  worker_status: Record<string, unknown>;
  providers_summary: Array<Record<string, unknown>>;
  recent_logs_redacted: string[];
}

// ---------- Google Flow Bridge (Google AI Pro Primary Workflow) ----------

export type BillingSource = 'SUBSCRIPTION_CREDITS' | 'API_BILLING' | 'EXTERNAL_PAID_CREDITS';

export interface FlowReferenceAssetItem {
  asset_id: string;
  label: string;
  url: string;
  kind: string;
}

export interface FlowCharacterRefItem {
  bible_id: string;
  name: string;
  description: string;
  costume: string;
  locked: boolean;
  reference_asset_id: string | null;
  reference_image_url: string | null;
}

export interface FlowScenePackagePreview {
  scene_id: string;
  scene_order: number;
  scene_code: string;
  scene_title: string;
  duration_sec: number;
  aspect_ratio: string;
  prepared_prompt: string;
  narration_text: string;
  camera_notes: string;
  model_recommendation: string;
  image_references: FlowReferenceAssetItem[];
  character_references: FlowCharacterRefItem[];
  takes_count: number;
  selected_take_id: string | null;
  has_locked_approved_take: boolean;
}

export interface FlowBridgeWorkspaceData {
  project_id: string;
  project_title: string;
  project_status: ProjectStatus;
  project_aspect_ratio: string;
  flow_url: string;
  default_provider_key: string;
  prefer_google_flow_subscription: boolean;
  enable_paid_video_api: boolean;
  subscription_takes_count: number;
  api_takes_count: number;
  scenes: FlowScenePackagePreview[];
  takes: VideoTakeItem[];
  limitation_notice: string;
}

export interface FlowScenePackageExportData {
  project_id: string;
  scene_id: string;
  scene_code: string;
  bundle_asset_id: string;
  download_url: string;
  filename: string;
  flow_url: string;
  prepared_prompt: string;
  aspect_ratio: string;
  duration_sec: number;
  model_recommendation: string;
  included_image_refs: number;
  included_character_refs: number;
  instructions: string[];
}

export interface FlowProjectExportData {
  project_id: string;
  project_title: string;
  bundle_asset_id: string;
  download_url: string;
  filename: string;
  flow_url: string;
  scenes_exported: number;
  total_reference_files: number;
  instructions: string[];
}

export interface FlowBatchImportResponseData {
  project_id: string;
  billing_source: string;
  imported_count: number;
  failed_count: number;
  preserved_approved_takes: number;
  results: Array<{
    filename: string;
    ok: boolean;
    scene_id: string | null;
    scene_code: string | null;
    take: VideoTakeItem | null;
    mapping_reason: string;
    error: string | null;
  }>;
}

export interface TakeoutArchiveImportData {
  project_id: string;
  archive_filename: string;
  billing_source: string;
  imported_videos: Array<{
    archive_path: string;
    scene_id: string;
    scene_code: string;
    take: VideoTakeItem;
    extracted_prompt: string | null;
    extracted_model: string | null;
    mapping_reason: string;
  }>;
  imported_images: Array<{
    archive_path: string;
    asset_id: string;
    asset_url: string;
    label: string;
    width: number | null;
    height: number | null;
    extracted_prompt: string | null;
    matched_character: string | null;
  }>;
  unrecognized_entries: Array<{
    archive_path: string;
    reason: string;
  }>;
  metadata_files_parsed: number;
  warnings: string[];
  created_at: string;
}

// ---------- M10: Remotion Video Production Engine ----------

export type ProductionModeType =
  | 'MOTION_GRAPHICS'
  | 'CINEMATIC_AI'
  | 'REAL_FOOTAGE'
  | 'FLAT_VECTOR_MUSIC_VIDEO'
  | 'EXPLAINER_2D'
  | 'STYLIZED_3D_STORY';

export type RemotionSceneRenderer =
  | 'SVG_2D'
  | 'THREE_2D_IN_3D'
  | 'FLAT_VECTOR_MV'
  | 'LAYERED_2_5D'
  | 'PREMIUM_3D_CARTOON'
  | 'EXPLAINER_2D'
  | 'STYLIZED_3D_STORY';

export interface VideoSkillEntryData {
  id: string;
  name: string;
  summary: string;
  categories: string[];
  tags: string[];
  source_url: string;
  license_note: string;
  review_status: string;
  available: boolean;
  executions_enabled: boolean;
  paid_api: boolean;
  renderer?: string | null;
  remotion_mode?: RemotionSceneRenderer | null;
  source_revision?: string | null;
}

export interface VideoSkillCatalogData {
  read_only: boolean;
  total: number;
  categories: string[];
  skills: VideoSkillEntryData[];
}

export type VideoSkillRendererChoice =
  | 'AUTO'
  | 'REMOTION'
  | 'HYPERFRAMES'
  | 'THREE_JS'
  | 'GSAP'
  | 'MANIM_GL'
  | 'BLENDER_MCP';

export interface VideoSkillRouteRequest {
  scene: {
    scene_id: string;
    title: string;
    visual_description: string;
    narration_text?: string;
    shot_type?: string;
    camera_movement?: string;
    duration_sec: number;
  };
  storyboard?: {
    title?: string;
    summary?: string;
    visual_direction?: string;
    scene_titles?: string[];
  };
  manual_renderer?: VideoSkillRendererChoice;
}

export type VideoSkillRendererStage =
  | 'PRODUCTION'
  | 'EXPERIMENTAL'
  | 'EVALUATION_ONLY'
  | 'DISABLED';

export interface RendererAdapterStatusData {
  renderer: string;
  display_name: string;
  stage: VideoSkillRendererStage;
  available_locally: boolean;
  production_enabled: boolean;
  deterministic_verified: boolean;
  fallback_renderer: 'REMOTION';
  supported_categories: string[];
  license_note: string;
  notes: string;
  adapter_path?: string | null;
  estimated_cost_usd: 0;
}

export interface VideoSkillRenderersData {
  primary_renderer: 'REMOTION';
  free_only_enforced: true;
  renderers: RendererAdapterStatusData[];
}

export interface VideoSkillRouteData {
  category: string;
  category_label: string;
  recommended_renderer: string;
  requested_renderer: VideoSkillRendererChoice;
  active_renderer: 'REMOTION';
  remotion_mode: RemotionSceneRenderer;
  recommended_skill_id: string;
  active_skill_id: string;
  confidence: 'LOW' | 'MEDIUM' | 'HIGH';
  reasons: string[];
  fallback_applied: boolean;
  fallback_reason: string | null;
  renderer_stage?: VideoSkillRendererStage;
  experimental_adapter_available?: boolean;
  matched_skills?: VideoSkillEntryData[];
  routing_duration_ms?: number;
  renderer_input: Record<string, unknown>;
  execution: { performed: false; network_used: false; estimated_cost_usd: 0 };
}

export interface VideoSkillStoryboardRouteRequest {
  storyboard?: {
    title?: string;
    summary?: string;
    visual_direction?: string;
    scene_titles?: string[];
  };
  scenes: Array<{
    scene_id: string;
    title: string;
    visual_description: string;
    narration_text?: string;
    shot_type?: string;
    camera_movement?: string;
    duration_sec: number;
  }>;
  manual_overrides?: Record<string, VideoSkillRendererChoice>;
}

export interface VideoSkillStoryboardSceneRouteData {
  scene_id: string;
  scene_title: string;
  route: VideoSkillRouteData;
}

export interface VideoSkillStoryboardRouteData {
  storyboard_title: string;
  total_scenes: number;
  fallback_count: number;
  renderer_breakdown: Record<string, number>;
  category_breakdown: Record<string, number>;
  routing_duration_ms: number;
  routes: VideoSkillStoryboardSceneRouteData[];
  execution: { performed: false; network_used: false; estimated_cost_usd: 0 };
}

export type VideoEngineDemoId =
  | 'remotion-gsap'
  | 'threejs-scene'
  | 'hyperframes-html'
  | 'remotion-primary';

export interface VideoEngineDemoItemData {
  id: VideoEngineDemoId;
  title: string;
  subtitle: string;
  renderer: string;
  stage: VideoSkillRendererStage;
  composition_id: string;
  file_name: string;
  relative_path: string;
  video_url: string;
  exists: boolean;
  size_bytes: number | null;
  width: number;
  height: number;
  fps: number;
  duration_sec: number;
  frames: number;
  codec: string;
  deterministic_verified: boolean;
  can_render_locally: boolean;
  render_command: string;
  highlights: string[];
  limitations: string[];
  estimated_cost_usd: 0;
}

export interface VideoEngineDemoCatalogData {
  demos: VideoEngineDemoItemData[];
  showcase_storyboard: VideoSkillStoryboardRouteRequest;
  free_only_enforced: true;
  blender_postponed: true;
}

export interface VideoEngineDemoRenderData {
  demo_id: VideoEngineDemoId;
  ok: boolean;
  status: 'COMPLETED' | 'FALLBACK_RECOMMENDED';
  elapsed_ms: number;
  output_relative_path: string | null;
  output_url: string | null;
  size_bytes: number | null;
  overwrote_canonical: false;
  fallback_recommended: boolean;
  fallback_renderer: 'REMOTION';
  message: string;
  estimated_cost_usd: 0;
}

// =========================================================================
// M12.2: Character Studio (Reusable Character Profiles, Bible & Storyboard)
// =========================================================================

export type CharacterSpecies =
  | 'HUMAN'
  | 'GHOST'
  | 'SPIRIT'
  | 'CREATURE'
  | 'ANIMAL'
  | 'BACKGROUND_CHARACTER'
  | 'FANTASY'
  | 'ROBOT'
  | 'OTHER';
export type CharacterStatus = 'DRAFT' | 'ACTIVE' | 'ARCHIVED';
export type CharacterArtStylePreset =
  | 'CHIBI_HORROR'
  | 'REALISTIC_3D'
  | 'STYLIZED_3D'
  | 'ANIME'
  | 'CARTOON'
  | 'PIXAR_INSPIRED'
  | 'CINEMATIC_REALISM'
  | 'ILLUSTRATION_2D'
  | 'CUSTOM';
export type CharacterReferenceImageType =
  | 'PORTRAIT'
  | 'FULL_BODY'
  | 'FRONT_VIEW'
  | 'SIDE_VIEW'
  | 'BACK_VIEW'
  | 'FACE_CLOSEUP'
  | 'EXPRESSION'
  | 'OUTFIT'
  | 'OTHER';

export interface CharacterReferenceImageUpdatePayload {
  reference_type?: CharacterReferenceImageType;
  label?: string;
  notes?: string;
  is_primary?: boolean;
}

export interface PhysicalAppearanceData {
  face_shape: string;
  eye_shape: string;
  eye_color: string;
  hair_style: string;
  hair_color: string;
  skin_fur_surface_color: string;
  body_type: string;
  height_proportions: string;
  distinctive_features: string[];
  other_physical_details: string;
}

export interface AlternateOutfitData {
  name: string;
  description: string;
  shoes: string;
  accessories: string[];
  primary_color: string;
  secondary_color: string;
  material: string;
}

export interface OutfitAccessoriesData {
  main_outfit: string;
  secondary_outfit: string;
  shoes: string;
  accessories: string[];
  primary_color: string;
  secondary_color: string;
  material: string;
  clothing_constraints: string;
  lock_core_outfit: boolean;
  additional_outfits: AlternateOutfitData[];
}

export interface ArtDirectionData {
  style_preset: CharacterArtStylePreset;
  custom_style_notes: string;
  rendering_notes: string;
}

export interface PersonalityBehaviorData {
  personality_traits: string[];
  strengths: string[];
  weaknesses: string[];
  habits: string[];
  facial_expression_style: string;
  body_language: string;
  speaking_style: string;
  voice_description: string;
}

export interface ImmutableTraitsData {
  face_identity: string;
  eye_color: string;
  hair_identity: string;
  body_proportions: string;
  distinctive_features: string[];
  core_outfit_locked: boolean;
  core_outfit: string;
  signature_accessories: string[];
  main_color_palette: string[];
}

export interface FlexibleTraitsData {
  facial_expression: string;
  pose: string;
  action: string;
  camera_angle: string;
  lighting: string;
  scene_environment: string;
  outfit_variation_allowed: boolean;
  outfit_variation_note: string;
  props: string[];
}

export interface CharacterConsistencyRulesData {
  consistency_prompt: string;
  negative_prompt: string;
  appearance_constraints: string[];
  outfit_constraints: string[];
  scene_flexibility_rules: string[];
}

export interface CharacterBibleData {
  immutable_traits: ImmutableTraitsData;
  flexible_traits: FlexibleTraitsData;
  consistency_rules: CharacterConsistencyRulesData;
  visual_consistency_disclaimer: string;
}

export interface CharacterReferenceImageData {
  id: string;
  character_id: string;
  asset_id: string;
  reference_type: CharacterReferenceImageType;
  label: string;
  notes: string;
  is_primary: boolean;
  source_kind?: 'USER_UPLOAD' | 'AI_LOCAL_COMFYUI';
  generated_image_id?: string | null;
  image_url: string;
  mime_type: string;
  size_bytes: number;
  width: number | null;
  height: number | null;
  original_filename: string | null;
  created_at: string;
}

export interface CharacterVersionData {
  id: string;
  character_id: string;
  version_no: number;
  change_summary: string;
  created_at: string;
}

export interface SceneCharacterAssignmentData {
  id: string;
  scene_id: string;
  project_id: string;
  scene_title: string;
  scene_order: number;
  project_title: string;
  character_id: string;
  character_code: string;
  character_name: string;
  character_version_no: number;
  character_current_version_no: number;
  action: string;
  expression: string;
  pose: string;
  outfit_override: string;
  scene_specific_prompt: string;
  assembled_scene_prompt: string;
  thumbnail_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface CharacterSummaryData {
  id: string;
  character_code: string;
  name: string;
  nickname: string;
  short_description: string;
  role: string;
  species: CharacterSpecies;
  art_style_preset: CharacterArtStylePreset;
  status: CharacterStatus;
  is_demo: boolean;
  current_version_no: number;
  tags: string[];
  primary_color: string;
  secondary_color: string;
  thumbnail_url: string | null;
  reference_images_count: number;
  assigned_scenes_count: number;
  created_at: string;
  updated_at: string;
}

export interface CharacterDetailData {
  id: string;
  character_code: string;
  name: string;
  nickname: string;
  short_description: string;
  role: string;
  character_type: string;
  gender_presentation: string;
  age_appearance: string;
  species: CharacterSpecies;
  tags: string[];
  physical_appearance: PhysicalAppearanceData;
  outfit_accessories: OutfitAccessoriesData;
  art_direction: ArtDirectionData;
  personality_behavior: PersonalityBehaviorData;
  character_bible: CharacterBibleData;
  art_style_preset: CharacterArtStylePreset;
  status: CharacterStatus;
  is_demo: boolean;
  current_version_no: number;
  thumbnail_url: string | null;
  reference_images: CharacterReferenceImageData[];
  versions: CharacterVersionData[];
  scene_assignments: SceneCharacterAssignmentData[];
  created_at: string;
  updated_at: string;
}

export interface CharacterListData {
  total: number;
  items: CharacterSummaryData[];
}

export interface CharacterCreatePayload {
  name: string;
  nickname?: string;
  short_description?: string;
  role?: string;
  character_type?: string;
  gender_presentation?: string;
  age_appearance?: string;
  species?: CharacterSpecies;
  tags?: string[];
  physical_appearance?: PhysicalAppearanceData;
  outfit_accessories?: OutfitAccessoriesData;
  art_direction?: ArtDirectionData;
  personality_behavior?: PersonalityBehaviorData;
  character_bible?: CharacterBibleData | null;
  status?: CharacterStatus;
  change_summary?: string;
}

export interface CharacterUpdatePayload extends Partial<CharacterCreatePayload> {
  auto_sync_bible?: boolean;
}

export interface CharacterPromptBuildRequest {
  pose?: string;
  expression?: string;
  action?: string;
  environment?: string;
  camera_angle?: string;
  lighting?: string;
  outfit_override?: string;
}

export interface CharacterPromptBuildData {
  character_id: string;
  character_code: string;
  character_name: string;
  version_no: number;
  character_identity: string;
  face_description: string;
  physical_appearance: string;
  outfit: string;
  color_palette: string[];
  visual_style: string;
  pose_expression: string;
  environment: string;
  consistency_constraints: string[];
  negative_prompt: string;
  assembled_prompt: string;
  image_generated: false;
  generation_mode: 'LOCAL_TEMPLATE_FREE_ONLY';
  estimated_cost_usd: 0;
  notice: string;
}

export interface CharacterAssistData {
  character: CharacterDetailData;
  normalized_summary: string;
  appearance_prompt: string;
  negative_prompt: string;
  generation_mode: 'LOCAL_TEMPLATE_FREE_ONLY';
  image_generated: false;
  estimated_cost_usd: 0;
  free_only_notice: string;
}

export interface SceneCharacterAssignmentUpsertPayload {
  character_id: string;
  character_version_no?: number;
  action?: string;
  expression?: string;
  pose?: string;
  outfit_override?: string;
  scene_specific_prompt?: string;
}

// =========================================================================
// M12.3: Local AI Character Image Generation (ComfyUI)
// =========================================================================

export type GeneratedImageType = 'PORTRAIT' | 'HALF_BODY' | 'FULL_BODY';
export type GeneratedImageOrientation = 'PORTRAIT' | 'SQUARE' | 'LANDSCAPE';
export type GenerationJobStatus = 'WAITING' | 'QUEUED' | 'GENERATING' | 'COMPLETED' | 'FAILED';

export interface LocalImageEngineStatusData {
  engine: 'COMFYUI_LOCAL';
  comfyui_url: string;
  online: boolean;
  model_ready: boolean;
  available_checkpoints: string[];
  recommended_checkpoint: string;
  gpu_name: string | null;
  vram_total_mb: number | null;
  vram_free_mb: number | null;
  cloud_disabled: true;
  free_only_enforced: true;
  estimated_cost_usd: 0;
  message: string;
  setup_instructions: string[];
}

export interface CharacterGenerateImagePayload {
  art_style?: CharacterArtStylePreset;
  image_type: GeneratedImageType;
  orientation: GeneratedImageOrientation;
  width: number;
  height: number;
  steps: number;
  cfg_scale: number;
  sampler_name: string;
  scheduler: string;
  seed?: number | null;
  checkpoint_name?: string | null;
  prompt_override?: string | null;
  negative_prompt_override?: string | null;
  background_style?: string;
  auto_save_to_gallery?: boolean;
  auto_set_primary?: boolean;
  wait_for_completion?: boolean;
}

export interface CharacterGeneratedImageData {
  id: string;
  character_id: string;
  character_version_no: number;
  asset_id: string | null;
  image_url: string | null;
  file_path: string | null;
  reference_image_id: string | null;
  base_image_asset_id: string | null;
  engine: string;
  generation_source: 'AI_LOCAL_COMFYUI';
  checkpoint_name: string;
  workflow_template: string;
  status: GenerationJobStatus;
  comfyui_prompt_id: string | null;
  image_type: GeneratedImageType;
  orientation: GeneratedImageOrientation;
  art_style: string;
  width: number;
  height: number;
  steps: number;
  cfg_scale: number;
  sampler_name: string;
  scheduler: string;
  seed: number;
  prompt: string;
  negative_prompt: string;
  elapsed_ms: number | null;
  error_message: string | null;
  saved_to_gallery: boolean;
  is_primary_avatar: boolean;
  estimated_cost_usd: 0;
  created_at: string;
  updated_at: string;
}

export interface CharacterGeneratedImageListData {
  total: number;
  items: CharacterGeneratedImageData[];
}

export interface CharacterApproveGeneratedImagePayload {
  reference_type?: CharacterReferenceImageType;
  label?: string;
  notes?: string;
  set_as_primary?: boolean;
}

export interface RemotionRuntimeStatus {
  node_available: boolean;
  node_version: string | null;
  remotion_installed: boolean;
  remotion_version: string | null;
  browser_executable: string | null;
  ffmpeg_available: boolean;
  license_note: string;
  ready_to_render: boolean;
}

export interface RemotionMotionComposition {
  title: string;
  production_mode: ProductionModeType;
  audio_mode?: AudioModeType;
  width: number;
  height: number;
  fps: 30 | 60;
  theme: {
    palette_id?: string;
    bg_primary: string;
    bg_secondary: string;
    accent_primary: string;
    accent_secondary: string;
    text_primary: string;
    text_muted: string;
    cinematic_grade?: string;
  };
  audio: {
    voiceover_url?: string | null;
    voiceover_volume?: number;
    song_url?: string | null;
    song_volume?: number;
    music_url?: string | null;
    music_volume?: number;
    duck_music_during_voice?: boolean;
    fade_out_sec?: number;
  };
  subtitles: {
    enabled: boolean;
    style?: 'KARAOKE_PILL' | 'CINEMATIC_BAR' | 'MINIMAL_BOTTOM';
    cues: Array<{ start_sec: number; end_sec: number; text: string }>;
  };
  music_sync?: {
    enabled: boolean;
    bpm?: number;
    beat_markers_sec?: number[];
    waveform_peaks?: number[];
    visualizer_style?: 'SPECTRUM_BARS' | 'WAVE_RIBBON' | 'PULSE_RING' | 'NONE';
    lyrics_style?: 'KARAOKE_SWEEP' | 'LYRIC_FOCUS_CENTER' | 'CINEMATIC_LYRIC_STACK';
    timing_source?: string;
    lyrics_cues?: Array<{
      line_id?: string;
      section_label?: string;
      text: string;
      start_sec: number;
      end_sec: number;
      words?: Array<{ word: string; start_sec: number; end_sec: number }>;
    }>;
    hybrid_segments?: Array<{
      segment_id?: string;
      start_sec: number;
      end_sec: number;
      mode: 'SINGING' | 'NARRATION' | 'DIALOGUE' | 'INSTRUMENTAL';
      note?: string;
    }>;
  };
  scenes: Array<{
    scene_id: string;
    scene_code: string;
    title: string;
    duration_sec: number;
    narration_text?: string;
    renderer?: RemotionSceneRenderer;
    transition_in?: 'FADE' | 'SLIDE_LEFT' | 'SLIDE_UP' | 'ZOOM_IN' | 'WIPE' | 'CUT';
    backdrop: {
      type: 'TECH_CITY' | 'SUBWAY_TRAIN' | 'DEV_WORKSPACE' | 'DATA_GRID' | 'COSMOS_GRADIENT' | 'FOOTAGE_ONLY';
      time_of_day: 'DAWN' | 'DAY' | 'SUNSET' | 'NIGHT' | 'NEON_NIGHT';
      parallax_speed?: number;
      particles?: 'NONE' | 'BOKEH' | 'CODE_RAIN' | 'STARS' | 'RAIN_STREAKS';
    };
    media_layer?: {
      asset_url?: string | null;
      media_type: 'NONE' | 'VIDEO' | 'IMAGE';
      fit?: 'COVER' | 'CONTAIN';
      ken_burns?: 'NONE' | 'ZOOM_IN' | 'ZOOM_OUT' | 'PAN_LEFT' | 'PAN_RIGHT';
      opacity?: number;
      overlay_dim?: number;
    };
    actors?: Array<Record<string, unknown>>;
    flat_vector_scene?: Record<string, unknown> | null;
    explainer_2d_scene?: Record<string, unknown> | null;
    typography: {
      kicker?: string | null;
      headline: string;
      subheadline?: string | null;
      animation?: 'SPRING_UP' | 'WORD_POP' | 'TYPEWRITER' | 'SLIDE_SPLIT';
      position?: 'TOP' | 'CENTER' | 'LOWER_THIRD';
      highlight_words?: string[];
    };
    hud?: {
      time_badge?: string | null;
      show_scene_code?: boolean;
      show_progress_bar?: boolean;
    };
  }>;
}

export interface RemotionCompositionRecord {
  id: string;
  project_id: string;
  production_mode: ProductionModeType;
  aspect_ratio: string;
  width: number;
  height: number;
  fps: 30 | 60;
  approval_status: string;
  version_no: number;
  total_duration_sec: number;
  total_frames: number;
  composition: RemotionMotionComposition;
  updated_at: string;
}

export interface RemotionWorkspaceData {
  project_id: string;
  project_title: string;
  project_aspect_ratio: string;
  runtime: RemotionRuntimeStatus;
  composition_record: RemotionCompositionRecord;
  available_voiceovers: Array<{
    id: string;
    title: string;
    url: string | null;
    duration_ms: number | null;
    voice_id: string | null;
  }>;
  available_music: Array<{
    id: string;
    title: string;
    url: string | null;
    duration_ms: number | null;
    rights_note: string | null;
  }>;
  selected_takes_count: number;
  scenes_count: number;
  recent_remotion_renders: RenderOutputItem[];
}

// ---------- Audio System Update: Singing, Lyrics & Music Timeline ----------

export interface LyricSectionItem {
  section_id: string;
  label: string;
  lines: string[];
}

export interface WordTimingItem {
  word: string;
  start_sec: number;
  end_sec: number;
}

export interface LyricLineTimingItem {
  line_id: string;
  section_label: string;
  text: string;
  start_sec: number;
  end_sec: number;
  words: WordTimingItem[];
}

export interface HybridSegmentItem {
  segment_id: string;
  start_sec: number;
  end_sec: number;
  mode: 'SINGING' | 'NARRATION' | 'DIALOGUE' | 'INSTRUMENTAL';
  note: string;
}

export interface MusicTimelineData {
  timing_source: 'UNSYNCED' | 'AUDIO_ANALYSIS_DRAFT' | 'USER_EDITED' | 'PROVIDER_SYNCED';
  estimated_bpm: number | null;
  duration_ms: number | null;
  sample_rate?: number | null;
  channels?: number | null;
  audio_codec?: string | null;
  analyzer_engine?: string | null;
  waveform_peaks: number[];
  onset_markers_sec?: number[];
  beat_markers_sec: number[];
  segments?: Array<{ start_sec: number; end_sec: number; label: string; energy: number }>;
  lyrics_timings: LyricLineTimingItem[];
  scene_sync_markers: Array<Record<string, unknown>>;
  hybrid_segments: HybridSegmentItem[];
}

export interface MusicProviderCatalogItem {
  provider_key: string;
  display_name: string;
  api_status: string;
  cost_classification: 'FREE_LOCAL' | 'FREE_WEB_MANUAL' | 'PAID_DISABLED' | string;
  is_active_in_current_mode: boolean;
  disabled_reason?: string | null;
  is_free: boolean;
  requires_subscription: boolean;
  requires_prepaid_credits: boolean;
  requires_api_billing: boolean;
  commercial_usage_allowed: boolean;
  download_allowed: boolean;
  api_available: boolean;
  supports_vocals: boolean;
  supports_instrumental: boolean;
  supports_vietnamese_lyrics: boolean;
  vietnamese_vocal_quality_note: string;
  supports_word_timestamps: boolean;
  genres: string[];
  max_duration_sec: number;
  pricing_note: string;
  commercial_rights_note: string;
  requires_paid_api: boolean;
  default_model: string;
  is_configured: boolean;
  credential_env_var: string | null;
  external_url?: string | null;
}

export interface FreeNarrationProviderItem {
  provider_key: string;
  display_name: string;
  cost_classification: string;
  is_active_in_current_mode: boolean;
  disabled_reason?: string | null;
  is_free: boolean;
  requires_subscription: boolean;
  requires_prepaid_credits: boolean;
  requires_api_billing: boolean;
  commercial_usage_allowed: boolean;
  download_allowed: boolean;
  api_available: boolean;
  supports_vietnamese: boolean;
  notes: string;
}

export interface FreeOnlyPolicyStatus {
  audio_mode: string;
  allow_paid_providers: boolean;
  allow_paid_api_calls: boolean;
  enable_auto_billing: boolean;
  is_free_only: boolean;
}

export interface ManualMusicHandoffData {
  cost_classification: string;
  title: string;
  genre: string;
  tempo_bpm: number;
  mood: string;
  musical_key: string;
  suggested_instruments: string[];
  arrangement_description: string;
  music_prompt: string;
  google_ai_studio_lyrics_prompt: string;
  export_text: string;
  external_web_tools: Array<{ name: string; url: string; note: string }>;
}

export interface SongProjectData {
  id: string;
  project_id: string;
  title: string;
  genre: string;
  mood: string;
  vocal_style: string;
  tempo_bpm: number;
  musical_key: string;
  language: string;
  target_duration_sec: number;
  instrumental_only: boolean;
  lyrics_sections: LyricSectionItem[];
  full_lyrics_text: string;
  music_prompt: string;
  lyrics_approval_status: string;
  music_approval_status: string;
  version_no: number;
  versions_history: Array<{
    version_no: number;
    title: string;
    genre: string;
    mood: string;
    saved_at: string;
  }>;
  originality_check: { passed: boolean; warnings: string[]; note?: string };
  selected_song_track_id: string | null;
  timeline: MusicTimelineData;
  updated_at: string;
}

export interface MusicAudioTrackItem {
  id: string;
  project_id: string;
  track_type: string;
  audio_role: string;
  title: string;
  provider: string;
  model: string | null;
  voice_id: string | null;
  audio_url: string | null;
  duration_ms: number | null;
  volume_db: number;
  start_offset_ms: number;
  ducking_enabled: boolean;
  rights_note: string | null;
  bpm: number | null;
  waveform_peaks: number[];
  beat_markers_sec: number[];
  approval_status: string;
  created_at: string;
}

export interface MusicStudioWorkspaceData {
  project_id: string;
  project_title: string;
  audio_mode: AudioModeType;
  free_only_policy: FreeOnlyPolicyStatus;
  song_project: SongProjectData;
  audio_tracks: MusicAudioTrackItem[];
  music_providers: MusicProviderCatalogItem[];
  disabled_paid_providers: MusicProviderCatalogItem[];
  narration_providers: FreeNarrationProviderItem[];
  copyright_notice: string;
  tts_separation_notice: string;
}

// ---------- M10 Antigravity AI Filmmaking Pipeline (Three.js + Style Blueprint + Captions) ----------

export interface VideoMdData {
  reference_id: string;
  analysis_id: string;
  reference_title: string;
  shot_count: number;
  shots: Array<{
    shot_index: number;
    start_sec: number;
    end_sec: number;
    timestamp_label: string;
    origin_hypothesis: string;
    composition: string;
    subject: string;
    camera_angle: string;
    camera_movement: string;
    lighting: string;
    color: string;
    motion: string;
    editing: string;
    sound: string;
    creative_technique: string;
    evidence_confidence: string;
  }>;
  markdown_content: string;
  evidence_warning: string;
}

export interface StyleBlueprintSpecData {
  art_direction: string;
  visual_identity: string;
  color_palette: string[];
  lighting: string;
  character_design_principles: string;
  environment_style: string;
  camera_language: string;
  movement_style: string;
  editing_pace: string;
  typography: string;
  sound_design: string;
  transition_techniques: string;
  non_copying_guardrail: string;
}

export interface StyleBlueprintData {
  id: string;
  collection_id: string | null;
  title: string;
  version_no: number;
  approval_status: string;
  blueprint: StyleBlueprintSpecData;
  markdown_content: string;
  versions_history: Array<{ version_no: number; change_note: string; created_at: string }>;
  source_reference_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface CaptionWordData {
  word: string;
  start_sec: number;
  end_sec: number;
  highlight: boolean;
}

export interface CaptionStyleData {
  position: 'TOP' | 'CENTER' | 'LOWER_THIRD' | 'BOTTOM';
  font_family: 'BE_VIETNAM_PRO' | 'SYSTEM_SANS';
  font_size: number;
  max_chars_per_line: number;
  max_lines: number;
  entry_effect: 'NONE' | 'FADE' | 'SLIDE_UP' | 'POP' | 'TYPEWRITER';
}

export interface CaptionGroupData {
  group_index: number;
  start_sec: number;
  end_sec: number;
  text: string;
  words: CaptionWordData[];
  line_break_after?: number[];
}

export interface CaptionTrackData {
  id: string;
  project_id: string;
  title: string;
  preset: 'TIKTOK_BOLD_POP' | 'CINEMATIC_CLEAN' | 'NEON_KARAOKE';
  grouping_mode: 'SEMANTIC_PHRASE' | 'GROUP_1_3_WORDS' | 'SENTENCE';
  timing_source: 'PROVIDER_SYNCED' | 'AUDIO_ANALYSIS_DRAFT' | 'USER_EDITED';
  timing_provenance_note: string;
  proofread_status: 'DRAFT' | 'APPROVED';
  original_transcript: string;
  transcript_approved: boolean;
  semantic_audit?: {
    verbatim_preserved: boolean;
    unicode_nfc_valid: boolean;
    broken_compounds_count: number;
    dangling_connectors_count: number;
    warnings: string[];
  } | null;
  word_count: number;
  words: CaptionWordData[];
  groups: CaptionGroupData[];
  style?: CaptionStyleData;
  highlighted_keywords: string[];
  ass_content: string;
  words_json_url: string | null;
  captions_ass_url: string | null;
  updated_at: string;
}

export interface StoryboardQualityAuditData {
  project_id: string;
  overall_status: 'PASS' | 'PASS_WITH_WARNINGS' | 'FAIL';
  scene_count: number;
  unique_cameras: number;
  unique_environments: number;
  criteria: Array<{
    criterion_key: string;
    label: string;
    status: 'PASS' | 'WARNING' | 'FAIL';
    detail: string;
  }>;
  scene_scores: Array<{
    scene_id: string;
    scene_code: string;
    title: string;
    duration_sec: number;
    camera: string;
    environment: string;
    character_pose: string;
    action_summary: string;
    review_status: 'PENDING' | 'APPROVED' | 'NEEDS_REVISION';
    has_concrete_action: boolean;
    narration_aligned: boolean;
  }>;
}

export interface ContactSheetData {
  project_id: string;
  scene_count: number;
  contact_sheet_url: string;
  contact_sheet_path: string;
  scenes: Array<Record<string, unknown>>;
}

export interface ScenePreviewData {
  project_id: string;
  scene_id: string;
  scene_code: string;
  review_status: string;
  preview_video_url: string | null;
  still_image_url: string | null;
  duration_sec: number;
  width: number;
  height: number;
}

export interface HardwareProfileData {
  gpu_name: string;
  total_ram_gb: number;
  cuda_available: boolean;
  recommended_preset: string;
  recommended_three_concurrency: number;
  gl_backend: string;
  high_res_1440p_warning: string;
  optimization_rules: string[];
}

export interface RenderQAReportData {
  overall_status: 'PASS' | 'PASS_WITH_WARNINGS' | 'FAIL';
  hardware_profile: HardwareProfileData;
  checks: Array<{
    check_key: string;
    label: string;
    status: 'PASS' | 'WARNING' | 'FAIL';
    detail: string;
  }>;
  markdown_report: string;
}

export interface DualRenderResultData {
  preset_key: string;
  target_width: number;
  target_height: number;
  fps: number;
  clean_master: Record<string, unknown> | null;
  captioned_final: Record<string, unknown> | null;
  qa_report: RenderQAReportData;
  report_markdown_path: string | null;
}

// ---------- M10.3: Flat Vector Music Video Engine ----------

export interface FlatVectorCatalogData {
  production_mode: string;
  supported_aspect_ratios: Array<{
    key: '16:9' | '9:16';
    label: string;
    width: number;
    height: number;
    fps: number;
  }>;
  colors: Array<{ key: string; label: string; bg: string; text: string; accent: string }>;
  assets: Array<{ kind: string; label: string; category: string }>;
  layouts: Array<{ key: string; label: string }>;
  typography_styles: Array<{ key: string; label: string }>;
  transitions: Array<{ key: string; label: string }>;
  saved_style_presets: Array<{
    id: string;
    title: string;
    version_no: number;
    approval_status: string;
    color_presets: string[];
    typography_presets: string[];
    asset_collection: string[];
    scene_templates: string[];
    transition_presets: string[];
    music_sync_settings: Record<string, unknown>;
    updated_at: string | null;
  }>;
}

export interface FlatVectorDualAspectRenderData {
  project_id: string;
  production_mode: string;
  preview_render: Record<string, unknown> | null;
  horizontal_16_9: Record<string, unknown> | null;
  vertical_9_16: Record<string, unknown> | null;
  qa_horizontal: RenderQAReportData | null;
  qa_vertical: RenderQAReportData | null;
  report_markdown_path: string | null;
}

// ---------- M10.4: Advanced Visual Quality & Diversity Engine ----------

export interface LookDevSpecData {
  exposure: number;
  contrast: number;
  saturation: number;
  temperature: number;
  tint: number;
  color_grading: string;
  bloom: number;
  depth_of_field: number;
  vignette: number;
  film_grain: number;
  ambient_lighting: number;
  shadows: number;
  highlights: number;
}

export interface VisualStyleBlueprintData {
  style_key: string;
  label: string;
  tagline: string;
  recommended_renderer: string;
  art_direction: string;
  visual_language: string;
  color_palette: string[];
  lighting: string;
  composition: string;
  texture: string;
  character_design: string;
  environment_design: string;
  camera_language: string;
  motion_style: string;
  typography: string;
  background_treatment: string;
  transition_style: string;
  default_look_dev: LookDevSpecData;
  vector_clean_mode: boolean;
}

export interface VisualDiversityCatalogData {
  styles: VisualStyleBlueprintData[];
  shot_types: Array<{ key: string; label: string; default_pos: string }>;
  asset_categories: Array<{ key: string; label: string }>;
  image_providers: Array<{
    provider: string;
    label: string;
    cost_tier: string;
    is_free: boolean;
    requires_api_billing: boolean;
    active_in_free_only: boolean;
    available: boolean;
    note: string;
  }>;
  free_only_active: boolean;
  creative_memory: {
    reference_videos: Array<{ id: string; title: string; platform: string }>;
    style_blueprints: Array<{ id: string; title: string; approval_status: string; version_no: number }>;
    character_profiles: Array<{ id: string; name: string; description: string; spec: Record<string, unknown> }>;
    environment_presets: Array<{ id: string; name: string; description: string; spec: Record<string, unknown> }>;
  };
}

export interface VisualCreativeBriefData {
  id: string;
  project_id: string;
  style_key: string;
  style_blueprint_id: string | null;
  title: string;
  generation_source: string;
  approval_status: string;
  version_no: number;
  input_context: Record<string, unknown>;
  brief: Record<string, unknown>;
  creative_memory_refs: Record<string, unknown>;
  look_dev: LookDevSpecData;
  updated_at: string;
}

export interface KeyframeCandidateData {
  id: string;
  asset_id: string;
  image_url: string;
  scene_id: string | null;
  provider: string;
  model: string;
  prompt: string;
  asset_category: string;
  style_blueprint_id: string | null;
  project_id: string;
  reference_images: string[];
  generation_version: number;
  usage_rights_note: string | null;
  resolution: string;
  status: string;
  revision_note: string | null;
  metrics: Record<string, unknown>;
  created_at: string;
}

export interface KeyframeCompareData {
  project_id: string;
  scene_id: string | null;
  candidates: KeyframeCandidateData[];
  differences_summary: string[];
  recommended_candidate_id: string | null;
  has_approved_keyframe: boolean;
}

export interface ShotDiversityReportData {
  project_id: string;
  total_scenes: number;
  unique_shot_types: number;
  unique_styles: number;
  consecutive_shot_repeats: number;
  consecutive_position_repeats: number;
  diversity_score_pct: number;
  status: 'PASS' | 'WARNING' | 'FAIL';
  warnings: string[];
  recommendations: string[];
  scenes: Array<{
    scene_code: string;
    title: string;
    style_key: string;
    shot_type: string;
    subject_position: string;
    camera_motion: string;
    environment_name: string;
    has_approved_keyframe: boolean;
  }>;
}

export interface VisualQAReportData {
  project_id: string;
  overall_status: 'PASS' | 'PASS_WITH_WARNINGS' | 'FAIL';
  checks: Array<{
    check_key: string;
    label: string;
    status: 'PASS' | 'WARNING' | 'FAIL';
    detail: string;
    evidence?: string | null;
  }>;
  warnings_count: number;
  fails_count: number;
  contact_sheet_url: string | null;
  contact_sheet_path: string | null;
}

// ---------- M11.1: EXPLAINER_2D Production Engine ----------

export interface Explainer2DCatalogData {
  production_mode: string;
  free_only_active: boolean;
  themes: Array<{ key: string; label: string; accent: string }>;
  composition_presets: Array<{ key: string; label: string }>;
  transition_presets: Array<{ key: string; label: string }>;
  objects: Array<{ kind: string; label: string }>;
  character_actions: Array<{ key: string; label: string }>;
  camera_motions: Array<{ key: string; label: string }>;
  water_states: Array<{ key: string; label: string }>;
  caption_provenance_values: string[];
  reusable_components: string[];
}

export interface Explainer2DRenderResultData {
  project_id: string;
  production_mode: string;
  preset: string;
  width: number;
  height: number;
  fps: number;
  render_output: Record<string, unknown>;
  contact_sheet_url: string | null;
  contact_sheet_path: string | null;
  qa_overall_status: 'PASS' | 'PASS_WITH_WARNINGS' | 'FAIL';
  qa_checks: Array<{
    check_key: string;
    label: string;
    status: 'PASS' | 'WARNING' | 'FAIL';
    detail: string;
  }>;
}

// ---------- Free Creative Asset & Vietnamese Audio Integration ----------

export interface ExternalImageProviderInfo {
  provider_key: string;
  display_name: string;
  provider_category: 'FREE_LOCAL' | 'FREE_WEB_MANUAL' | 'SUBSCRIPTION_INCLUDED' | 'PAID_DISABLED';
  website_url: string | null;
  creation_method: 'MANUAL' | 'API' | 'LOCAL';
  is_free_only_allowed: boolean;
  supports_svg: boolean;
  supports_transparency: boolean;
  download_guidance_vi: string;
  license_warning_vi: string;
  automation_note_vi: string;
}

export interface ImagePromptBuildResponse {
  provider_key: string;
  provider_display_name: string;
  provider_category: string;
  website_url: string | null;
  prompt_en: string;
  prompt_vi_summary: string;
  negative_prompt_hint: string;
  recommended_aspect_ratio: string;
  download_guidance_vi: string;
  license_warning_vi: string;
}

export interface CreativeAssetItem {
  id: string;
  project_id: string;
  asset_id: string;
  bible_id: string | null;
  scene_id: string | null;
  title: string;
  asset_role: string;
  asset_origin: string;
  origin_badge_vi: string;
  provider: string;
  provider_category: string;
  model: string | null;
  source_url: string | null;
  original_prompt: string;
  reference_asset_ids: string[];
  creation_method: string;
  license_note: string;
  commercial_usage_status: string;
  aspect_ratio: string;
  width: number | null;
  height: number | null;
  has_transparency: boolean;
  expression_tag: string | null;
  pose_tag: string | null;
  lighting_variant: string;
  svg_layers: { layers?: Array<{ id: string; label: string }>; colors?: string[]; inkscape_compatible?: boolean };
  version_no: number;
  approval_status: 'DRAFT' | 'APPROVED' | 'REJECTED';
  qa_report: {
    overall_status?: 'PASS' | 'WARN' | 'FAIL';
    checks?: Array<{ check_key: string; label_vi: string; status: 'PASS' | 'WARN' | 'FAIL'; detail_vi: string }>;
  };
  mime_type: string;
  size_bytes: number;
  asset_url: string;
  created_at: string;
  updated_at: string;
}

export interface CreativeAssetStudioWorkspaceData {
  project_id: string;
  free_only_policy: Record<string, unknown>;
  providers: ExternalImageProviderInfo[];
  vector_and_raster_tools: Array<{
    tool_key: string;
    name: string;
    official_url: string;
    installed_locally: boolean;
    handoff_mode: string;
    capabilities: string[];
  }>;
  assets: CreativeAssetItem[];
  character_bibles: Array<{ id: string; name: string; description: string; locked: boolean }>;
  environment_bibles: Array<{ id: string; name: string; description: string; locked: boolean }>;
  scenes: Array<{ id: string; scene_order: number; title: string; selected_image_asset_id: string | null }>;
}

export interface AudioQACheckItemData {
  check_key: string;
  label_vi: string;
  status: 'PASS' | 'WARN' | 'FAIL';
  measured_value: string;
  detail_vi: string;
}

export interface AudioQAReportData {
  overall_status: 'PASS' | 'WARN' | 'FAIL';
  sample_rate_hz: number;
  duration_sec: number;
  peak_dbfs: number;
  rms_dbfs: number;
  clipped_samples: number;
  silence_ratio_pct: number;
  leading_silence_sec: number;
  trailing_silence_sec: number;
  pronunciation_status: 'PENDING_REVIEW' | 'APPROVED' | 'NEEDS_EDIT';
  checks: AudioQACheckItemData[];
}

export interface VoiceTrackItemData {
  id: string;
  project_id: string;
  scene_id: string | null;
  track_type: string;
  title: string;
  voice_id: string | null;
  provider: string;
  model: string | null;
  transcript_text: string;
  asset_id: string | null;
  audio_url: string | null;
  duration_ms: number | null;
  volume_db: number;
  ducking_enabled: boolean;
  rights_note: string | null;
  approval_status: string;
  waveform: number[];
  qa_report: AudioQAReportData | null;
  sidecar_metrics: Record<string, unknown>;
  created_at: string;
}

export interface VoiceStudioWorkspaceData {
  project_id: string;
  free_only_policy: Record<string, unknown>;
  sidecar_health: {
    ok: boolean;
    sidecar_mode?: string;
    low_ram_warning?: boolean;
    memory?: { total_ram_mb: number; avail_ram_mb: number; used_pct: number };
    active_jobs?: string[];
  };
  providers: Array<{
    provider_key: string;
    class_name: string;
    display_name: string;
    tier: 'PRIMARY' | 'OPTIONAL' | 'MANUAL_FALLBACK' | 'PAID_DISABLED';
    provider_category: string;
    license_name: string;
    is_active: boolean;
    estimated_peak_ram_mb: number;
    sample_rate_hz: number;
    avg_rtf_measured: number | null;
    voices: Array<{ id: string; label: string; gender: string }>;
    notes_vi: string;
  }>;
  audacity_workflow: {
    tool_name: string;
    official_url: string;
    installed_locally: boolean;
    handoff_mode: string;
  };
  tracks: VoiceTrackItemData[];
}

// ---------- H2-H7: Vietnamese Horror Film Studio Production ----------

export interface HorrorScreenplayGenerateData {
  story_id: string;
  version: HorrorStoryVersionItem;
  engine: 'LOCAL_TEMPLATE_RULES';
  ai_generated: false;
  beats: Array<{
    beat_index: number;
    beat_type: string;
    title: string;
    duration_sec: number;
    voiceover_text: string;
    visual_direction: string;
    shot_type: string;
    camera_movement: string;
    lighting: string;
    mood: string;
    location: string;
    props: string[];
  }>;
  voiceover_script: string;
  disclaimer: string;
}

export interface HorrorStoryboardBreakdownData {
  project_id: string;
  story_id: string;
  screenplay_version_id: string;
  storyboard_id: string;
  scenes_created: number;
  storyboard_approval_status: string;
  shots: Array<{
    scene_id: string;
    shot_code: string;
    title: string;
    duration_sec: number;
    narration_text: string;
    camera_angle: string;
    camera_movement: string;
    lighting: string;
    image_prompt: string;
    renderer_recommendation: string;
    approval_status: string;
  }>;
  note: string;
}

export interface HorrorEnvironmentItem {
  id: string;
  project_id: string | null;
  env_code: string;
  name: string;
  category: string;
  description: string;
  visual_bible: Record<string, unknown>;
  lighting: string;
  time_of_day: string;
  palette: string[];
  camera_presets: string[];
  reference_asset_id: string | null;
  reference_image_url: string | null;
  version_no: number;
  approval_status: string;
  checkpoint_name: string;
  seed: number | null;
  prompt: string;
  negative_prompt: string;
  created_at: string;
  updated_at: string;
}

export interface HorrorPropItem {
  id: string;
  project_id: string | null;
  prop_code: string;
  name: string;
  category: string;
  description: string;
  visual_bible: Record<string, unknown>;
  lighting: string;
  palette: string[];
  reference_asset_id: string | null;
  reference_image_url: string | null;
  version_no: number;
  approval_status: string;
  checkpoint_name: string;
  seed: number | null;
  prompt: string;
  negative_prompt: string;
  created_at: string;
  updated_at: string;
}

export interface SceneGeneratedImageItem {
  id: string;
  project_id: string;
  scene_id: string;
  asset_id: string | null;
  image_url: string | null;
  file_path: string | null;
  character_ids: Array<Record<string, unknown>>;
  environment_id: string | null;
  prop_ids: string[];
  art_bible_snapshot: Record<string, unknown>;
  engine: string;
  checkpoint_name: string;
  workflow_template: string;
  status: string;
  comfyui_prompt_id: string | null;
  width: number;
  height: number;
  steps: number;
  cfg_scale: number;
  sampler_name: string;
  scheduler: string;
  seed: number;
  prompt: string;
  negative_prompt: string;
  consistency_limitation_note: string;
  approval_status: string;
  is_selected_for_scene: boolean;
  elapsed_ms: number | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface BlenderLocalStatusData {
  mode: 'BLENDER_LOCAL';
  blender_mcp_enabled: false;
  blender_mcp_policy: string;
  installed: boolean;
  executable_path: string | null;
  version: string | null;
  max_concurrency: number;
  fallback_renderer: 'REMOTION';
  available_templates: string[];
  message: string;
}

export interface HorrorFilmVisualQAData {
  skill_id: string;
  project_id: string;
  qa_passed: boolean;
  checks: Array<{ check_id: string; status: 'PASS' | 'WARN' | 'FAIL'; detail: string }>;
  blocking_issues: string[];
  warnings: string[];
}
