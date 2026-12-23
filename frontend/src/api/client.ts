import type {
  ApiErrorPayload,
  ApplicationMode,
  ApplyKnowledgeResult,
  AppSettingsPayload,
  AppSettingsResponse,
  AudioRenderWorkspaceData,
  AudioTrackItem,
  BackupInfoItem,
  BackupRestoreData,
  BackupVerifyData,
  BibleType,
  BillingSource,
  ContentMode,
  ContentStyleApplicationItem,
  CreativeTechniqueItem,
  DashboardSummary,
  DiagnosticsData,
  FilmActItem,
  FilmWorkspaceData,
  FlowBatchImportResponseData,
  FlowBridgeWorkspaceData,
  FlowHandoffExportData,
  FlowProjectExportData,
  FlowScenePackageExportData,
  GenerateScriptResult,
  GenerationJob,
  HealthResponse,
  KnowledgeCategoryOption,
  KnowledgeSearchResult,
  PlatformType,
  ProjectBibleItem,
  ProjectDetail,
  ProjectListItem,
  ProjectType,
  ProviderConfig,
  ProviderTestResult,
  ReferenceVideoDetail,
  ReferenceVideoListItem,
  RenderEstimateData,
  RenderOutputItem,
  ResearchSource,
  RetrievePreviewData,
  RewriteSectionResult,
  ScriptData,
  ScriptSection,
  SourceType,
  StoryboardDetail,
  StyleCollectionDetail,
  StyleCollectionListItem,
  SubtitleTrackData,
  TakeoutArchiveImportData,
  TempCleanupData,
  UsageLedgerItem,
  UsageSummary,
  VerificationStatus,
  VideoAnalysisReportData,
  VideoTakeItem,
  VideoWorkspaceData,
  VisualCandidateItem,
  VisualCandidateStatus,
  VisualGenerationBatchResult,
  VisualReferenceAssetItem,
  VisualWorkspaceData,
} from '../types/api';

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail?: string;
  readonly retryable: boolean;

  constructor(status: number, payload: ApiErrorPayload) {
    const message = payload.message || payload.detail || `Lỗi máy chủ (${status})`;
    super(message);
    this.status = status;
    this.code = payload.code || `HTTP_${status}`;
    this.detail = payload.detail;
    this.retryable = Boolean(payload.retryable);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (res.status === 204) {
    return undefined as T;
  }

  const text = await res.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { message: text };
    }
  }

  if (!res.ok) {
    const errPayload = (parsed && typeof parsed === 'object' ? parsed : {}) as ApiErrorPayload;
    throw new ApiClientError(res.status, errPayload);
  }

  return parsed as T;
}

export const api = {
  getHealth: () => request<HealthResponse>('/api/v1/health'),
  getDashboard: () => request<DashboardSummary>('/api/v1/dashboard'),

  listProjects: (params?: { project_type?: string; status?: string; q?: string }) => {
    const search = new URLSearchParams();
    if (params?.project_type) search.set('project_type', params.project_type);
    if (params?.status) search.set('status', params.status);
    if (params?.q) search.set('q', params.q);
    const qs = search.toString();
    return request<ProjectListItem[]>(`/api/v1/projects${qs ? `?${qs}` : ''}`);
  },

  createProject: (payload: {
    title: string;
    project_type?: ProjectType;
    description?: string;
    platform?: PlatformType;
    aspect_ratio?: string;
    target_duration_sec?: number;
    language?: string;
    brief?: {
      topic: string;
      category?: string;
      target_audience?: string;
      tone?: string;
      content_mode?: ContentMode;
      narration_style?: string;
      visual_style?: string;
      additional_instructions?: string;
    };
  }) =>
    request<ProjectDetail>('/api/v1/projects', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getProject: (id: string) => request<ProjectDetail>(`/api/v1/projects/${id}`),

  updateProject: (
    id: string,
    payload: {
      title?: string;
      description?: string;
      platform?: PlatformType;
      aspect_ratio?: string;
      target_duration_sec?: number;
      language?: string;
      brief?: {
        topic: string;
        category: string;
        target_audience: string;
        tone: string;
        content_mode: ContentMode;
        narration_style: string;
        visual_style: string;
        additional_instructions?: string | null;
      };
    },
  ) =>
    request<ProjectDetail>(`/api/v1/projects/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteProject: (id: string) =>
    request<void>(`/api/v1/projects/${id}`, { method: 'DELETE' }),

  addResearchSource: (
    projectId: string,
    payload: {
      title: string;
      url?: string;
      publisher?: string;
      excerpt?: string;
      source_type: SourceType;
      verification_status?: VerificationStatus;
    },
  ) =>
    request<ResearchSource>(`/api/v1/projects/${projectId}/sources`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteResearchSource: (projectId: string, sourceId: string) =>
    request<void>(`/api/v1/projects/${projectId}/sources/${sourceId}`, {
      method: 'DELETE',
    }),

  getScript: (projectId: string) => request<ScriptData>(`/api/v1/projects/${projectId}/script`),

  generateScript: (
    projectId: string,
    payload?: { custom_instruction?: string; model_override?: string },
  ) =>
    request<GenerateScriptResult>(`/api/v1/projects/${projectId}/generate-script`, {
      method: 'POST',
      body: JSON.stringify(payload ?? {}),
    }),

  saveScript: (
    projectId: string,
    payload: {
      title?: string;
      sections: ScriptSection[];
      change_summary?: string;
      create_new_version?: boolean;
    },
  ) =>
    request<ScriptData>(`/api/v1/projects/${projectId}/script`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  createScriptVersion: (
    projectId: string,
    payload: {
      title?: string;
      sections: ScriptSection[];
      change_summary: string;
    },
  ) =>
    request<ScriptData>(`/api/v1/projects/${projectId}/script/versions`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  rewriteScriptSection: (
    projectId: string,
    payload: {
      section_id?: string;
      action: 'REWRITE' | 'REGENERATE_HOOK' | 'REGENERATE_ENDING' | 'SHORTEN' | 'EXPAND';
      instruction?: string;
      model_override?: string;
    },
  ) =>
    request<RewriteSectionResult>(`/api/v1/projects/${projectId}/script/rewrite-section`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  approveScript: (projectId: string, userNote?: string) =>
    request<{ script: ScriptData; project_status: string }>(
      `/api/v1/projects/${projectId}/approve-script`,
      {
        method: 'POST',
        body: JSON.stringify({ user_note: userNote || null }),
      },
    ),

  listProviders: () => request<ProviderConfig[]>('/api/v1/providers'),

  updateProvider: (
    providerKey: string,
    payload: { enabled?: boolean; default_model?: string; region?: string },
  ) =>
    request<ProviderConfig>(`/api/v1/providers/${providerKey}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  testProvider: (providerKey: string) =>
    request<ProviderTestResult>(`/api/v1/providers/${providerKey}/test`, {
      method: 'POST',
    }),

  listJobs: (status?: string) =>
    request<GenerationJob[]>(`/api/v1/jobs${status ? `?status=${encodeURIComponent(status)}` : ''}`),

  cancelJob: (jobId: string) =>
    request<GenerationJob>(`/api/v1/jobs/${jobId}/cancel`, { method: 'POST' }),

  retryJob: (jobId: string) =>
    request<GenerationJob>(`/api/v1/jobs/${jobId}/retry`, { method: 'POST' }),

  getUsageSummary: () => request<UsageSummary>('/api/v1/usage/summary'),
  listUsageLedger: () => request<UsageLedgerItem[]>('/api/v1/usage/ledger'),

  getSettings: () => request<AppSettingsResponse>('/api/v1/settings'),
  updateSettings: (payload: AppSettingsPayload) =>
    request<AppSettingsResponse>('/api/v1/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // M2: Video Reference Lab
  listReferences: () => request<ReferenceVideoListItem[]>('/api/v1/references'),
  getReference: (refId: string) => request<ReferenceVideoDetail>(`/api/v1/references/${refId}`),
  deleteReference: (refId: string) =>
    request<void>(`/api/v1/references/${refId}`, { method: 'DELETE' }),

  ingestReferenceUrl: (payload: { url: string; title?: string; rights_note?: string }) =>
    request<ReferenceVideoDetail>('/api/v1/references/urls', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadReferenceVideo: async (params: {
    file: File;
    title?: string;
    rights_note?: string;
    reference_id?: string;
  }): Promise<ReferenceVideoDetail> => {
    const form = new FormData();
    form.append('file', params.file);
    if (params.title) form.append('title', params.title);
    if (params.rights_note) form.append('rights_note', params.rights_note);
    if (params.reference_id) form.append('reference_id', params.reference_id);

    const res = await fetch('/api/v1/references/uploads', {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    let parsed: unknown = null;
    if (text) {
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = { message: text };
      }
    }
    if (!res.ok) {
      const errPayload = (parsed && typeof parsed === 'object' ? parsed : {}) as ApiErrorPayload;
      throw new ApiClientError(res.status, errPayload);
    }
    return parsed as ReferenceVideoDetail;
  },

  saveReferenceTranscript: (refId: string, payload: { language: string; text: string }) =>
    request<ReferenceVideoDetail>(`/api/v1/references/${refId}/transcript`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  analyzeReference: (
    refId: string,
    payload?: { modules?: Record<string, boolean>; model_override?: string; run_async?: boolean },
  ) =>
    request<{ job_id: string; job_status: string; reference: ReferenceVideoDetail }>(
      `/api/v1/references/${refId}/analyze`,
      {
        method: 'POST',
        body: JSON.stringify(payload ?? { run_async: true }),
      },
    ),

  approveReferenceInsights: (
    refId: string,
    payload: { insight_ids: string[]; deselect_others?: boolean },
  ) =>
    request<VideoAnalysisReportData>(`/api/v1/references/${refId}/approve-insights`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // M3: Creative Knowledge Base
  listKnowledgeCategories: () => request<KnowledgeCategoryOption[]>('/api/v1/knowledge/categories'),

  searchKnowledge: (params: {
    q: string;
    category?: string;
    tag?: string;
    include_archived?: boolean;
    min_rating?: number;
  }) => {
    const sp = new URLSearchParams();
    sp.set('q', params.q);
    if (params.category && params.category !== 'all') sp.set('category', params.category);
    if (params.tag) sp.set('tag', params.tag);
    if (params.include_archived) sp.set('include_archived', 'true');
    if (params.min_rating) sp.set('min_rating', String(params.min_rating));
    return request<KnowledgeSearchResult>(`/api/v1/knowledge/search?${sp.toString()}`);
  },

  saveInsightsToKnowledge: (payload: {
    reference_video_id: string;
    insight_ids: string[];
    collection_id?: string | null;
    new_collection_name?: string | null;
    new_collection_category?: string;
    new_collection_summary?: string | null;
  }) =>
    request<{
      saved_count: number;
      techniques: CreativeTechniqueItem[];
      style_collection: StyleCollectionDetail | null;
    }>('/api/v1/knowledge/from-insights', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listStyles: (params?: {
    category?: string;
    include_archived?: boolean;
    sort_by?: string;
    q?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params?.category && params.category !== 'all') sp.set('category', params.category);
    if (params?.include_archived) sp.set('include_archived', 'true');
    if (params?.sort_by) sp.set('sort_by', params.sort_by);
    if (params?.q) sp.set('q', params.q);
    const qs = sp.toString();
    return request<StyleCollectionListItem[]>(`/api/v1/knowledge/styles${qs ? `?${qs}` : ''}`);
  },

  createStyle: (payload: {
    name: string;
    summary?: string;
    category?: string;
    tags?: string[];
    user_notes?: string;
    user_rating?: number;
    technique_ids?: string[];
    reference_video_ids?: string[];
  }) =>
    request<StyleCollectionDetail>('/api/v1/knowledge/styles', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getStyle: (styleId: string) =>
    request<StyleCollectionDetail>(`/api/v1/knowledge/styles/${styleId}`),

  updateStyle: (
    styleId: string,
    payload: {
      name?: string;
      summary?: string;
      category?: string;
      tags?: string[];
      user_notes?: string;
      user_rating?: number;
      is_archived?: boolean;
    },
  ) =>
    request<StyleCollectionDetail>(`/api/v1/knowledge/styles/${styleId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteStyle: (styleId: string) =>
    request<void>(`/api/v1/knowledge/styles/${styleId}`, { method: 'DELETE' }),

  attachTechniqueToStyle: (styleId: string, payload: { technique_id: string; priority?: number; usage_notes?: string }) =>
    request<StyleCollectionDetail>(`/api/v1/knowledge/styles/${styleId}/techniques`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  detachTechniqueFromStyle: (styleId: string, techniqueId: string) =>
    request<StyleCollectionDetail>(`/api/v1/knowledge/styles/${styleId}/techniques/${techniqueId}`, {
      method: 'DELETE',
    }),

  attachSourceToStyle: (styleId: string, payload: { reference_video_id: string; source_role?: string; notes?: string }) =>
    request<StyleCollectionDetail>(`/api/v1/knowledge/styles/${styleId}/sources`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  detachSourceFromStyle: (styleId: string, refId: string) =>
    request<StyleCollectionDetail>(`/api/v1/knowledge/styles/${styleId}/sources/${refId}`, {
      method: 'DELETE',
    }),

  listTechniques: (params?: {
    category?: string;
    tag?: string;
    include_archived?: boolean;
    min_rating?: number;
    q?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params?.category && params.category !== 'all') sp.set('category', params.category);
    if (params?.tag) sp.set('tag', params.tag);
    if (params?.include_archived) sp.set('include_archived', 'true');
    if (params?.min_rating) sp.set('min_rating', String(params.min_rating));
    if (params?.q) sp.set('q', params.q);
    const qs = sp.toString();
    return request<CreativeTechniqueItem[]>(`/api/v1/knowledge/techniques${qs ? `?${qs}` : ''}`);
  },

  createTechnique: (payload: Record<string, unknown>) =>
    request<CreativeTechniqueItem>('/api/v1/knowledge/techniques', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateTechnique: (techniqueId: string, payload: Record<string, unknown>) =>
    request<CreativeTechniqueItem>(`/api/v1/knowledge/techniques/${techniqueId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteTechnique: (techniqueId: string) =>
    request<void>(`/api/v1/knowledge/techniques/${techniqueId}`, { method: 'DELETE' }),

  mergeTechniques: (payload: {
    source_technique_ids: string[];
    merged_name: string;
    category?: string;
    archive_originals?: boolean;
  }) =>
    request<CreativeTechniqueItem>('/api/v1/knowledge/techniques/merge', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  splitTechnique: (
    techniqueId: string,
    payload: {
      parts: Array<{ name: string; category?: string; explanation?: string; prompt_fragment?: string; tags?: string[] }>;
      archive_original?: boolean;
    },
  ) =>
    request<CreativeTechniqueItem[]>(`/api/v1/knowledge/techniques/${techniqueId}/split`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // M4: Apply Learned Knowledge
  retrieveKnowledgePreview: (payload: {
    topic?: string;
    style_ids?: string[];
    technique_ids?: string[];
    application_mode?: ApplicationMode;
    include_fts_suggestions?: boolean;
    max_techniques?: number;
  }) =>
    request<RetrievePreviewData>('/api/v1/knowledge/retrieve-preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  applyKnowledgeToProject: (payload: {
    title?: string;
    topic: string;
    category?: string;
    target_audience?: string;
    platform?: PlatformType;
    aspect_ratio?: string;
    target_duration_sec?: number;
    language?: string;
    tone?: string;
    content_mode?: ContentMode;
    narration_style?: string;
    additional_instructions?: string;
    style_ids: string[];
    technique_ids: string[];
    application_mode: ApplicationMode;
    include_fts_suggestions: boolean;
    originality_strictness: 'HIGH' | 'BALANCED';
  }) =>
    request<ApplyKnowledgeResult>('/api/v1/knowledge/apply-to-project', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listProjectStyleApplications: (projectId: string) =>
    request<ContentStyleApplicationItem[]>(`/api/v1/knowledge/projects/${projectId}/applications`),

  // M5: Storyboard Studio & Visual Studio
  getStoryboard: (projectId: string) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard`),

  generateStoryboard: (
    projectId: string,
    payload?: {
      preserve_approved?: boolean;
      target_scene_count?: number;
      visual_direction?: string;
      auto_create_bibles?: boolean;
      model?: string;
    },
  ) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/generate`, {
      method: 'POST',
      body: JSON.stringify(payload ?? { preserve_approved: true, auto_create_bibles: true }),
    }),

  addScene: (
    projectId: string,
    payload: {
      title: string;
      duration_sec?: number;
      narration_text?: string;
      visual_description?: string;
      shot_type?: string;
      camera_angle?: string;
      camera_movement?: string;
      subject_movement?: string;
      lighting?: string;
      composition?: string;
      mood?: string;
      image_prompt?: string;
      video_prompt?: string;
      insert_after_scene_id?: string | null;
    },
  ) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/scenes`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateScene: (
    projectId: string,
    sceneId: string,
    payload: {
      title?: string;
      duration_sec?: number;
      narration_text?: string;
      visual_description?: string;
      shot_type?: string;
      camera_angle?: string;
      camera_movement?: string;
      subject_movement?: string;
      lighting?: string;
      composition?: string;
      mood?: string;
      image_prompt?: string;
      video_prompt?: string;
    },
  ) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/scenes/${sceneId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteScene: (projectId: string, sceneId: string) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/scenes/${sceneId}`, {
      method: 'DELETE',
    }),

  reorderScenes: (projectId: string, sceneIds: string[]) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/reorder`, {
      method: 'POST',
      body: JSON.stringify({ scene_ids: sceneIds }),
    }),

  splitScene: (projectId: string, sceneId: string, splitNarrationAt?: number) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/scenes/${sceneId}/split`, {
      method: 'POST',
      body: JSON.stringify(splitNarrationAt !== undefined ? { split_narration_at: splitNarrationAt } : {}),
    }),

  mergeScenes: (projectId: string, firstSceneId: string, secondSceneId: string) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/scenes/merge`, {
      method: 'POST',
      body: JSON.stringify({ first_scene_id: firstSceneId, second_scene_id: secondSceneId }),
    }),

  approveScene: (projectId: string, sceneId: string) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/scenes/${sceneId}/approve`, {
      method: 'POST',
    }),

  unlockScene: (projectId: string, sceneId: string) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/scenes/${sceneId}/unlock`, {
      method: 'POST',
    }),

  approveStoryboard: (projectId: string, userNote?: string) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/approve`, {
      method: 'POST',
      body: JSON.stringify({ user_note: userNote ?? null }),
    }),

  restoreStoryboardVersion: (projectId: string, versionNo: number) =>
    request<StoryboardDetail>(`/api/v1/projects/${projectId}/storyboard/restore`, {
      method: 'POST',
      body: JSON.stringify({ version_no: versionNo }),
    }),

  listBibles: (projectId: string) =>
    request<ProjectBibleItem[]>(`/api/v1/projects/${projectId}/bibles`),

  createBible: (
    projectId: string,
    payload: {
      bible_type: BibleType;
      name: string;
      description?: string;
      attributes_json?: Record<string, unknown>;
      locked?: boolean;
    },
  ) =>
    request<ProjectBibleItem>(`/api/v1/projects/${projectId}/bibles`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateBible: (
    projectId: string,
    bibleId: string,
    payload: {
      bible_type?: BibleType;
      name?: string;
      description?: string;
      attributes_json?: Record<string, unknown>;
      locked?: boolean;
      reference_asset_id?: string | null;
    },
  ) =>
    request<ProjectBibleItem>(`/api/v1/projects/${projectId}/bibles/${bibleId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteBible: (projectId: string, bibleId: string) =>
    request<void>(`/api/v1/projects/${projectId}/bibles/${bibleId}`, { method: 'DELETE' }),

  uploadBibleReferenceImage: async (
    projectId: string,
    bibleId: string,
    file: File,
  ): Promise<ProjectBibleItem> => {
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`/api/v1/projects/${projectId}/bibles/${bibleId}/reference-image`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    let parsed: unknown = null;
    if (text) {
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = { message: text };
      }
    }
    if (!res.ok) {
      const errPayload = (parsed && typeof parsed === 'object' ? parsed : {}) as ApiErrorPayload;
      throw new ApiClientError(res.status, errPayload);
    }
    return parsed as ProjectBibleItem;
  },

  getVisualWorkspace: (projectId: string) =>
    request<VisualWorkspaceData>(`/api/v1/projects/${projectId}/visuals`),

  uploadVisualReference: async (
    projectId: string,
    file: File,
    label?: string,
  ): Promise<VisualReferenceAssetItem> => {
    const form = new FormData();
    form.append('file', file);
    if (label) form.append('label', label);
    const res = await fetch(`/api/v1/projects/${projectId}/visuals/references`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    let parsed: unknown = null;
    if (text) {
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = { message: text };
      }
    }
    if (!res.ok) {
      const errPayload = (parsed && typeof parsed === 'object' ? parsed : {}) as ApiErrorPayload;
      throw new ApiClientError(res.status, errPayload);
    }
    return parsed as VisualReferenceAssetItem;
  },

  generateVisuals: (
    projectId: string,
    payload: {
      prompt: string;
      scene_id?: string | null;
      bible_id?: string | null;
      aspect_ratio?: string;
      num_candidates?: number;
      style_hint?: string | null;
      reference_asset_ids?: string[];
      include_locked_bibles?: boolean;
      model?: string | null;
      confirm_generation: boolean;
    },
  ) =>
    request<VisualGenerationBatchResult>(`/api/v1/projects/${projectId}/visuals/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateVisualCandidate: (
    projectId: string,
    candidateId: string,
    payload: {
      status?: VisualCandidateStatus;
      is_favorite?: boolean;
      attach_to_scene_id?: string | null;
      attach_to_bible_id?: string | null;
    },
  ) =>
    request<VisualCandidateItem>(`/api/v1/projects/${projectId}/visuals/candidates/${candidateId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteVisualCandidate: (projectId: string, candidateId: string) =>
    request<void>(`/api/v1/projects/${projectId}/visuals/candidates/${candidateId}`, {
      method: 'DELETE',
    }),

  approveVisuals: (projectId: string, userNote?: string) =>
    request<VisualWorkspaceData>(`/api/v1/projects/${projectId}/visuals/approve`, {
      method: 'POST',
      body: JSON.stringify({ user_note: userNote ?? null }),
    }),

  // M6: Video Takes & Google Flow Handoff
  getVideoWorkspace: (projectId: string) =>
    request<VideoWorkspaceData>(`/api/v1/projects/${projectId}/video-takes`),

  generateVideoTakes: (
    projectId: string,
    payload: {
      scene_id: string;
      prompt: string;
      aspect_ratio?: string;
      duration_seconds?: number;
      resolution?: string;
      num_takes?: number;
      use_scene_image?: boolean;
      negative_prompt?: string | null;
      model?: string | null;
      confirm_cost: boolean;
    },
  ) =>
    request<VideoTakeItem[]>(`/api/v1/projects/${projectId}/video-takes/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  exportFlowHandoff: (projectId: string, sceneId: string) =>
    request<FlowHandoffExportData>(
      `/api/v1/projects/${projectId}/scenes/${sceneId}/flow-handoff/export`,
      { method: 'POST' },
    ),

  importFlowTake: async (
    projectId: string,
    sceneId: string,
    file: File,
    opts?: { prompt_used?: string; notes?: string; source_model?: string },
  ): Promise<VideoTakeItem> => {
    const form = new FormData();
    form.append('file', file);
    if (opts?.prompt_used) form.append('prompt_used', opts.prompt_used);
    if (opts?.notes) form.append('notes', opts.notes);
    if (opts?.source_model) form.append('source_model', opts.source_model);
    const res = await fetch(
      `/api/v1/projects/${projectId}/scenes/${sceneId}/flow-handoff/import`,
      { method: 'POST', body: form },
    );
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as VideoTakeItem;
  },

  updateVideoTake: (
    projectId: string,
    takeId: string,
    payload: {
      status?: 'READY' | 'SELECTED' | 'REJECTED';
      is_favorite?: boolean;
      approval_locked?: boolean;
      billing_source?: BillingSource;
      notes?: string;
    },
  ) =>
    request<VideoTakeItem>(`/api/v1/projects/${projectId}/video-takes/${takeId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteVideoTake: (projectId: string, takeId: string) =>
    request<void>(`/api/v1/projects/${projectId}/video-takes/${takeId}`, { method: 'DELETE' }),

  // Google Flow Bridge (Google AI Pro Primary Workflow)
  getFlowBridgeWorkspace: (projectId: string) =>
    request<FlowBridgeWorkspaceData>(`/api/v1/projects/${projectId}/flow-bridge`),

  exportFlowScenePackage: (projectId: string, sceneId: string) =>
    request<FlowScenePackageExportData>(
      `/api/v1/projects/${projectId}/flow-bridge/scenes/${sceneId}/package`,
      { method: 'POST' },
    ),

  exportFlowProjectPackage: (projectId: string) =>
    request<FlowProjectExportData>(`/api/v1/projects/${projectId}/flow-bridge/export-all`, {
      method: 'POST',
    }),

  importFlowVideosBatch: async (
    projectId: string,
    files: File[],
    opts?: {
      scene_id?: string | null;
      prompt_used?: string;
      source_model?: string;
      billing_source?: BillingSource;
      notes?: string;
    },
  ): Promise<FlowBatchImportResponseData> => {
    const form = new FormData();
    for (const f of files) {
      form.append('files', f);
    }
    if (opts?.scene_id) form.append('scene_id', opts.scene_id);
    if (opts?.prompt_used) form.append('prompt_used', opts.prompt_used);
    if (opts?.source_model) form.append('source_model', opts.source_model);
    if (opts?.billing_source) form.append('billing_source', opts.billing_source);
    if (opts?.notes) form.append('notes', opts.notes);
    const res = await fetch(`/api/v1/projects/${projectId}/flow-bridge/import-batch`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as FlowBatchImportResponseData;
  },

  importTakeoutArchive: async (
    projectId: string,
    file: File,
    opts?: { default_scene_id?: string | null; billing_source?: BillingSource },
  ): Promise<TakeoutArchiveImportData> => {
    const form = new FormData();
    form.append('file', file);
    if (opts?.default_scene_id) form.append('default_scene_id', opts.default_scene_id);
    if (opts?.billing_source) form.append('billing_source', opts.billing_source);
    const res = await fetch(`/api/v1/projects/${projectId}/flow-bridge/import-archive`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as TakeoutArchiveImportData;
  },

  // M7: Audio, Subtitles & FFmpeg Render
  getAudioRenderWorkspace: (projectId: string) =>
    request<AudioRenderWorkspaceData>(`/api/v1/projects/${projectId}/audio-render`),

  generateTTS: (
    projectId: string,
    payload: {
      title: string;
      text: string;
      scene_id?: string | null;
      speaker_name?: string;
      voice_id?: string;
      language_code?: string;
      style_instruction?: string | null;
      volume_db?: number;
      confirm_cost: boolean;
    },
  ) =>
    request<AudioTrackItem>(`/api/v1/projects/${projectId}/audio/tts`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadAudioTrack: async (
    projectId: string,
    file: File,
    opts: { track_type: string; title?: string; volume_db?: number; rights_note?: string },
  ): Promise<AudioTrackItem> => {
    const form = new FormData();
    form.append('file', file);
    form.append('track_type', opts.track_type);
    if (opts.title) form.append('title', opts.title);
    if (opts.volume_db !== undefined) form.append('volume_db', String(opts.volume_db));
    if (opts.rights_note) form.append('rights_note', opts.rights_note);
    const res = await fetch(`/api/v1/projects/${projectId}/audio/upload`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as AudioTrackItem;
  },

  deleteAudioTrack: (projectId: string, trackId: string) =>
    request<void>(`/api/v1/projects/${projectId}/audio/${trackId}`, { method: 'DELETE' }),

  upsertSubtitles: (
    projectId: string,
    payload: {
      language?: string;
      format?: 'SRT' | 'ASS';
      content_text?: string;
      auto_generate_from_scenes?: boolean;
      burn_in?: boolean;
    },
  ) =>
    request<SubtitleTrackData>(`/api/v1/projects/${projectId}/subtitles`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  estimateRender: (projectId: string, preset: string) =>
    request<RenderEstimateData>(
      `/api/v1/projects/${projectId}/render/estimate?preset=${encodeURIComponent(preset)}`,
    ),

  executeRender: (
    projectId: string,
    payload: {
      title?: string;
      preset: string;
      burn_subtitles: boolean;
      audio_ducking: boolean;
      transition_type: 'CUT' | 'FADE';
    },
  ) =>
    request<RenderOutputItem>(`/api/v1/projects/${projectId}/render`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listRenders: (projectId?: string) =>
    request<RenderOutputItem[]>(
      `/api/v1/renders${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''}`,
    ),

  deleteRender: (renderId: string) =>
    request<void>(`/api/v1/renders/${renderId}`, { method: 'DELETE' }),

  // M8: AI Film Studio
  createFilmProject: (payload: {
    title: string;
    genre: string;
    aspect_ratio: string;
    target_duration_sec: number;
    logline?: string;
    premise?: string;
    world_setting?: string;
    director_notes?: string;
  }) =>
    request<FilmWorkspaceData>('/api/v1/films', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getFilmWorkspace: (projectId: string) =>
    request<FilmWorkspaceData>(`/api/v1/films/${projectId}`),

  updateFilmStoryBible: (
    projectId: string,
    payload: {
      genre?: string;
      logline?: string;
      premise?: string;
      theme?: string;
      world_setting?: string;
      plot_summary?: string;
      acts_json?: FilmActItem[];
      ending_notes?: string;
      aspect_ratio_style?: string;
      director_notes?: string;
    },
  ) =>
    request<FilmWorkspaceData>(`/api/v1/films/${projectId}/story-bible`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  approveFilmStoryBible: (projectId: string) =>
    request<FilmWorkspaceData>(`/api/v1/films/${projectId}/approve-story`, { method: 'POST' }),

  generateFilmScreenplay: (
    projectId: string,
    payload: { target_scenes?: number; director_prompt?: string },
  ) =>
    request<FilmWorkspaceData>(`/api/v1/films/${projectId}/generate-screenplay`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runFilmContinuityCheck: (projectId: string) =>
    request<FilmWorkspaceData>(`/api/v1/films/${projectId}/continuity-check`, { method: 'POST' }),

  toggleContinuityIssue: (projectId: string, issueId: string, resolved: boolean) =>
    request<FilmWorkspaceData>(
      `/api/v1/films/${projectId}/continuity/${issueId}?resolved=${resolved ? 'true' : 'false'}`,
      { method: 'PATCH' },
    ),

  // M9: Backup, Restore, Cleanup & Diagnostics
  listBackups: () => request<BackupInfoItem[]>('/api/v1/system/backups'),
  createBackup: () => request<BackupInfoItem>('/api/v1/system/backups', { method: 'POST' }),
  verifyBackup: (filename: string) =>
    request<BackupVerifyData>(`/api/v1/system/backups/${encodeURIComponent(filename)}/verify`, {
      method: 'POST',
    }),
  restoreBackup: (filename: string, confirmRestore: boolean) =>
    request<BackupRestoreData>('/api/v1/system/backups/restore', {
      method: 'POST',
      body: JSON.stringify({ filename, confirm_restore: confirmRestore }),
    }),
  cleanupTempFiles: () =>
    request<TempCleanupData>('/api/v1/system/cleanup-temp', { method: 'POST' }),
  getDiagnostics: () => request<DiagnosticsData>('/api/v1/system/diagnostics'),
};
