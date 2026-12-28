import type {
  ApiErrorPayload,
  ApplicationMode,
  ApplyKnowledgeResult,
  AppSettingsPayload,
  AppSettingsResponse,
  AudioModeType,
  AudioRenderWorkspaceData,
  AudioTrackItem,
  BackupInfoItem,
  BackupRestoreData,
  BackupVerifyData,
  BibleType,
  BillingSource,
  BlenderLocalStatusData,
  CaptionTrackData,
  CaptionWordData,
  CharacterApproveGeneratedImagePayload,
  CharacterAssistData,
  CharacterCreatePayload,
  CharacterDetailData,
  CharacterGenerateImagePayload,
  CharacterGeneratedImageData,
  CharacterGeneratedImageListData,
  CharacterListData,
  CharacterPromptBuildData,
  CharacterPromptBuildRequest,
  CharacterReferenceImageData,
  CharacterReferenceImageType,
  CharacterReferenceImageUpdatePayload,
  CharacterUpdatePayload,
  ContactSheetData,
  ContentMode,
  ContentStyleApplicationItem,
  CreativeTechniqueItem,
  DashboardSummary,
  DiagnosticsData,
  DualRenderResultData,
  Explainer2DCatalogData,
  Explainer2DRenderResultData,
  CreativeAssetItem,
  CreativeAssetStudioWorkspaceData,
  ImagePromptBuildResponse,
  VoiceStudioWorkspaceData,
  VoiceTrackItemData,
  FilmActItem,
  FilmWorkspaceData,
  FlatVectorCatalogData,
  FlatVectorDualAspectRenderData,
  FlowBatchImportResponseData,
  FlowBridgeWorkspaceData,
  FlowHandoffExportData,
  FlowProjectExportData,
  FlowScenePackageExportData,
  GenerateScriptResult,
  GenerationJob,
  HardwareProfileData,
  HealthResponse,
  HorrorStoryAnalysisData,
  HorrorStoryItem,
  HorrorStoryListData,
  HorrorEnvironmentItem,
  HorrorFilmVisualQAData,
  HorrorPropItem,
  HorrorScreenplayGenerateData,
  HorrorStoryboardBreakdownData,
  SceneGeneratedImageItem,
  HorrorStoryRightsStatus,
  HorrorStoryVersionKind,
  HybridSegmentItem,
  KeyframeCandidateData,
  KeyframeCompareData,
  KnowledgeCategoryOption,
  KnowledgeSearchResult,
  LocalImageEngineStatusData,
  LookDevSpecData,
  LyricLineTimingItem,
  LyricSectionItem,
  ManualMusicHandoffData,
  MusicStudioWorkspaceData,
  PlatformType,
  ProductionModeType,
  ProjectBibleItem,
  ProjectDetail,
  ProjectListItem,
  ProjectType,
  ProviderConfig,
  ProviderTestResult,
  ReferenceVideoDetail,
  ReferenceVideoListItem,
  RemotionCompositionRecord,
  RemotionMotionComposition,
  RemotionWorkspaceData,
  RenderEstimateData,
  RenderOutputItem,
  RenderQAReportData,
  ResearchSource,
  RetrievePreviewData,
  RewriteSectionResult,
  SceneCharacterAssignmentData,
  SceneCharacterAssignmentUpsertPayload,
  ScenePreviewData,
  ScriptData,
  ScriptSection,
  ShotDiversityReportData,
  SongProjectData,
  SourceType,
  StoryboardDetail,
  StoryboardQualityAuditData,
  StyleBlueprintData,
  StyleBlueprintSpecData,
  StyleCollectionDetail,
  StyleCollectionListItem,
  SubtitleTrackData,
  TakeoutArchiveImportData,
  TempCleanupData,
  UsageLedgerItem,
  UsageSummary,
  VerificationStatus,
  VideoAnalysisReportData,
  VideoEngineDemoCatalogData,
  VideoEngineDemoId,
  VideoEngineDemoRenderData,
  VideoMdData,
  VideoTakeItem,
  VideoSkillCatalogData,
  VideoSkillRenderersData,
  VideoSkillRouteData,
  VideoSkillRouteRequest,
  VideoSkillStoryboardRouteData,
  VideoSkillStoryboardRouteRequest,
  VideoWorkspaceData,
  VisualCandidateItem,
  VisualCandidateStatus,
  VisualCreativeBriefData,
  VisualDiversityCatalogData,
  VisualGenerationBatchResult,
  VisualQAReportData,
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
    audio_mode?: AudioModeType;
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

  listHorrorStories: (projectId: string) =>
    request<HorrorStoryListData>(`/api/v1/films/${projectId}/stories`),
  getHorrorStory: (projectId: string, storyId: string) =>
    request<HorrorStoryItem>(`/api/v1/films/${projectId}/stories/${storyId}`),
  createHorrorStory: (
    projectId: string,
    payload: {
      title: string;
      source_text: string;
      author?: string;
      source_name?: string;
      source_url?: string | null;
      rights_status: HorrorStoryRightsStatus;
      permission_notes?: string;
      genre?: string;
      expected_duration_sec?: number;
    },
  ) => request<HorrorStoryItem>(`/api/v1/films/${projectId}/stories`, {
    method: 'POST',
    body: JSON.stringify(payload),
  }),
  uploadHorrorStory: async (params: {
    projectId: string;
    file: File;
    title?: string;
    author?: string;
    source_name?: string;
    source_url?: string;
    rights_status: HorrorStoryRightsStatus;
    permission_notes?: string;
    genre?: string;
    expected_duration_sec?: number;
  }) => {
    const form = new FormData();
    form.append('file', params.file);
    for (const key of ['title', 'author', 'source_name', 'source_url', 'rights_status', 'permission_notes', 'genre', 'expected_duration_sec'] as const) {
      const value = params[key];
      if (value !== undefined && value !== null && value !== '') form.append(key, String(value));
    }
    return request<HorrorStoryItem>(`/api/v1/films/${params.projectId}/stories/upload`, {
      method: 'POST',
      body: form,
      headers: {},
    });
  },
  createHorrorStoryVersion: (
    projectId: string,
    storyId: string,
    payload: {
      version_kind: Exclude<HorrorStoryVersionKind, 'ANALYSIS'>;
      content_text: string;
      title?: string;
      based_on_version_id?: string | null;
      change_summary?: string;
      structured_json?: Record<string, unknown>;
    },
  ) => request<HorrorStoryItem>(`/api/v1/films/${projectId}/stories/${storyId}/versions`, {
    method: 'POST',
    body: JSON.stringify(payload),
  }),
  analyzeHorrorStoryLocally: (projectId: string, storyId: string) =>
    request<HorrorStoryAnalysisData>(`/api/v1/films/${projectId}/stories/${storyId}/analyze`, {
      method: 'POST',
    }),
  updateHorrorStoryMetadata: (
    projectId: string,
    storyId: string,
    payload: { rights_status?: HorrorStoryRightsStatus; permission_notes?: string; author?: string; source_name?: string; source_url?: string | null },
  ) => request<HorrorStoryItem>(`/api/v1/films/${projectId}/stories/${storyId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  }),
  confirmHorrorStoryPublicationRights: (projectId: string, storyId: string, confirmationNote = '') =>
    request<HorrorStoryItem>(`/api/v1/films/${projectId}/stories/${storyId}/publication-clearance`, {
      method: 'POST',
      body: JSON.stringify({ confirmed: true, confirmation_note: confirmationNote }),
    }),
  approveHorrorStoryVersion: (projectId: string, storyId: string, versionId: string, approvalNote = '') =>
    request<HorrorStoryItem>(`/api/v1/films/${projectId}/stories/${storyId}/versions/${versionId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approval_note: approvalNote }),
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

  // M10: Remotion Video Production Engine
  getVideoSkills: (params?: { category?: string; scene_type?: string; tag?: string; q?: string }) => {
    const search = new URLSearchParams();
    if (params?.category) search.set('category', params.category);
    if (params?.scene_type) search.set('scene_type', params.scene_type);
    if (params?.tag) search.set('tag', params.tag);
    if (params?.q) search.set('q', params.q);
    const qs = search.toString();
    return request<VideoSkillCatalogData>(`/api/v1/video-skills${qs ? `?${qs}` : ''}`);
  },
  getVideoRenderers: () => request<VideoSkillRenderersData>('/api/v1/video-skills/renderers'),
  routeVideoSkill: (payload: VideoSkillRouteRequest) =>
    request<VideoSkillRouteData>('/api/v1/video-skills/route', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  routeVideoStoryboard: (payload: VideoSkillStoryboardRouteRequest) =>
    request<VideoSkillStoryboardRouteData>('/api/v1/video-skills/route-storyboard', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getVideoDemos: () => request<VideoEngineDemoCatalogData>('/api/v1/video-skills/demos'),
  renderVideoDemo: (demoId: VideoEngineDemoId) =>
    request<VideoEngineDemoRenderData>(`/api/v1/video-skills/demos/${demoId}/render`, {
      method: 'POST',
    }),

  // M12.2: Character Studio
  listCharacters: (params?: { q?: string; art_style?: string; status?: string; species?: string }) => {
    const search = new URLSearchParams();
    if (params?.q) search.set('q', params.q);
    if (params?.art_style) search.set('art_style', params.art_style);
    if (params?.status) search.set('status', params.status);
    if (params?.species) search.set('species', params.species);
    const qs = search.toString();
    return request<CharacterListData>(`/api/v1/characters${qs ? `?${qs}` : ''}`);
  },
  createCharacter: (payload: CharacterCreatePayload) =>
    request<CharacterDetailData>('/api/v1/characters', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  seedDemoCharacter: () =>
    request<CharacterDetailData>('/api/v1/characters/seed-demo', {
      method: 'POST',
    }),
  getCharacter: (characterId: string) =>
    request<CharacterDetailData>(`/api/v1/characters/${characterId}`),
  updateCharacter: (characterId: string, payload: CharacterUpdatePayload) =>
    request<CharacterDetailData>(`/api/v1/characters/${characterId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  duplicateCharacter: (characterId: string) =>
    request<CharacterDetailData>(`/api/v1/characters/${characterId}/duplicate`, {
      method: 'POST',
    }),
  archiveCharacter: (characterId: string) =>
    request<CharacterDetailData>(`/api/v1/characters/${characterId}/archive`, {
      method: 'POST',
    }),
  deleteCharacter: (characterId: string) =>
    request<{ deleted: boolean; character_id: string }>(`/api/v1/characters/${characterId}`, {
      method: 'DELETE',
    }),
  assistCharacter: (
    characterId: string,
    payload: { preserve_manual_rules?: boolean; language?: 'vi' | 'en'; use_external_ai?: boolean } = {},
  ) =>
    request<CharacterAssistData>(`/api/v1/characters/${characterId}/assist`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  buildCharacterPrompt: (characterId: string, payload: CharacterPromptBuildRequest = {}) =>
    request<CharacterPromptBuildData>(`/api/v1/characters/${characterId}/prompt`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  uploadCharacterReference: async (
    characterId: string,
    file: File,
    opts: {
      reference_type: CharacterReferenceImageType;
      label?: string;
      notes?: string;
      set_as_primary?: boolean;
    },
  ): Promise<CharacterReferenceImageData> => {
    const form = new FormData();
    form.append('file', file);
    form.append('reference_type', opts.reference_type);
    form.append('label', opts.label ?? '');
    form.append('notes', opts.notes ?? '');
    form.append('set_as_primary', String(Boolean(opts.set_as_primary)));
    const res = await fetch(`/api/v1/characters/${characterId}/references`, {
      method: 'POST',
      body: form,
    });
    if (!res.ok) {
      let message = `Tải ảnh tham chiếu thất bại (${res.status})`;
      let detail: string | undefined;
      try {
        const body = await res.json();
        if (typeof body?.detail === 'string') message = body.detail;
        else if (body?.detail?.message) message = body.detail.message;
        else detail = JSON.stringify(body);
      } catch {
        // ignore JSON parse failure
      }
      throw new ApiClientError(res.status, { message, detail });
    }
    return (await res.json()) as CharacterReferenceImageData;
  },
  setPrimaryCharacterReference: (characterId: string, refImageId: string) =>
    request<CharacterDetailData>(
      `/api/v1/characters/${characterId}/references/${refImageId}/primary`,
      { method: 'POST' },
    ),
  updateCharacterReference: (
    characterId: string,
    refImageId: string,
    payload: CharacterReferenceImageUpdatePayload,
  ) =>
    request<CharacterDetailData>(
      `/api/v1/characters/${characterId}/references/${refImageId}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    ),
  deleteCharacterReference: (characterId: string, refImageId: string) =>
    request<{ deleted: boolean }>(
      `/api/v1/characters/${characterId}/references/${refImageId}`,
      { method: 'DELETE' },
    ),
  listSceneCharacters: (sceneId: string) =>
    request<SceneCharacterAssignmentData[]>(`/api/v1/storyboard/scenes/${sceneId}/characters`),
  upsertSceneCharacter: (sceneId: string, payload: SceneCharacterAssignmentUpsertPayload) =>
    request<SceneCharacterAssignmentData>(`/api/v1/storyboard/scenes/${sceneId}/characters`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteSceneCharacter: (sceneId: string, assignmentId: string) =>
    request<{ deleted: boolean }>(
      `/api/v1/storyboard/scenes/${sceneId}/characters/${assignmentId}`,
      { method: 'DELETE' },
    ),

  // M12.3: Local AI Character Image Generation (ComfyUI)
  getLocalImageEngineStatus: () =>
    request<LocalImageEngineStatusData>('/api/v1/characters/local-engine/status'),
  listCharacterGeneratedImages: (characterId: string) =>
    request<CharacterGeneratedImageListData>(`/api/v1/characters/${characterId}/generated-images`),
  generateCharacterImage: (characterId: string, payload: CharacterGenerateImagePayload) =>
    request<CharacterGeneratedImageData>(`/api/v1/characters/${characterId}/generate-image`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getCharacterGeneratedImage: (characterId: string, genId: string) =>
    request<CharacterGeneratedImageData>(
      `/api/v1/characters/${characterId}/generated-images/${genId}`,
    ),
  approveCharacterGeneratedImage: (
    characterId: string,
    genId: string,
    payload: CharacterApproveGeneratedImagePayload,
  ) =>
    request<CharacterDetailData>(
      `/api/v1/characters/${characterId}/generated-images/${genId}/approve`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  deleteCharacterGeneratedImage: (characterId: string, genId: string) =>
    request<{ deleted: boolean }>(
      `/api/v1/characters/${characterId}/generated-images/${genId}`,
      { method: 'DELETE' },
    ),

  getRemotionWorkspace: (projectId: string) =>
    request<RemotionWorkspaceData>(`/api/v1/projects/${projectId}/remotion`),

  generateRemotionConfig: (
    projectId: string,
    payload: {
      production_mode: ProductionModeType;
      aspect_ratio: '9:16' | '16:9';
      fps: 30 | 60;
      use_ai: boolean;
      style_direction?: string | null;
    },
  ) =>
    request<RemotionCompositionRecord>(`/api/v1/projects/${projectId}/remotion/generate-config`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  saveRemotionComposition: (
    projectId: string,
    payload: {
      production_mode: ProductionModeType;
      aspect_ratio: '9:16' | '16:9';
      fps: 30 | 60;
      composition: RemotionMotionComposition;
    },
  ) =>
    request<RemotionCompositionRecord>(`/api/v1/projects/${projectId}/remotion`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  approveRemotionComposition: (projectId: string, userNote?: string) =>
    request<RemotionCompositionRecord>(`/api/v1/projects/${projectId}/remotion/approve`, {
      method: 'POST',
      body: JSON.stringify({ user_note: userNote ?? null }),
    }),

  uploadRemotionFootage: async (
    projectId: string,
    sceneId: string,
    file: File,
  ): Promise<RemotionCompositionRecord> => {
    const form = new FormData();
    form.append('scene_id', sceneId);
    form.append('file', file);
    const res = await fetch(`/api/v1/projects/${projectId}/remotion/upload-footage`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as RemotionCompositionRecord;
  },

  renderRemotionVideo: (
    projectId: string,
    payload: {
      title?: string;
      aspect_ratio?: '9:16' | '16:9';
      fps?: 30 | 60;
      production_mode?: ProductionModeType;
      preview_mode?: boolean;
    },
  ) =>
    request<RenderOutputItem>(`/api/v1/projects/${projectId}/remotion/render`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Audio System Update: Singing, Lyrics & Music Timeline
  getMusicStudioWorkspace: (projectId: string) =>
    request<MusicStudioWorkspaceData>(`/api/v1/projects/${projectId}/music-studio`),

  updateProjectAudioMode: (projectId: string, audioMode: AudioModeType) =>
    request<MusicStudioWorkspaceData>(`/api/v1/projects/${projectId}/audio-mode`, {
      method: 'PATCH',
      body: JSON.stringify({ audio_mode: audioMode }),
    }),

  generateSongLyrics: (
    projectId: string,
    payload: {
      theme?: string;
      genre: string;
      mood: string;
      vocal_style: string;
      tempo_bpm: number;
      target_duration_sec: number;
      instrumental_only?: boolean;
      custom_instruction?: string;
    },
  ) =>
    request<SongProjectData>(`/api/v1/projects/${projectId}/music-studio/generate-lyrics`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateSongLyrics: (
    projectId: string,
    payload: {
      title?: string;
      genre?: string;
      mood?: string;
      vocal_style?: string;
      tempo_bpm?: number;
      musical_key?: string;
      target_duration_sec?: number;
      instrumental_only?: boolean;
      music_prompt?: string;
      sections?: LyricSectionItem[];
      restore_version_no?: number;
    },
  ) =>
    request<SongProjectData>(`/api/v1/projects/${projectId}/music-studio/lyrics`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  approveSongLyrics: (projectId: string, userNote?: string) =>
    request<SongProjectData>(`/api/v1/projects/${projectId}/music-studio/approve-lyrics`, {
      method: 'POST',
      body: JSON.stringify({ user_note: userNote ?? null }),
    }),

  generateSongAudio: (
    projectId: string,
    payload: {
      provider_key: string;
      model?: string;
      instrumental_only?: boolean;
      confirm_cost: boolean;
      confirm_original_rights: boolean;
    },
  ) =>
    request<MusicStudioWorkspaceData>(`/api/v1/projects/${projectId}/music-studio/generate-music`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  importSongAudio: async (
    projectId: string,
    file: File,
    opts: { audio_role: string; title?: string; rights_note: string },
  ): Promise<MusicStudioWorkspaceData> => {
    const form = new FormData();
    form.append('file', file);
    form.append('audio_role', opts.audio_role);
    if (opts.title) form.append('title', opts.title);
    form.append('rights_note', opts.rights_note);
    const res = await fetch(`/api/v1/projects/${projectId}/music-studio/import-music`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as MusicStudioWorkspaceData;
  },

  approveSongMusic: (projectId: string, trackId?: string, userNote?: string) =>
    request<MusicStudioWorkspaceData>(`/api/v1/projects/${projectId}/music-studio/approve-music`, {
      method: 'POST',
      body: JSON.stringify({ track_id: trackId ?? null, user_note: userNote ?? null }),
    }),

  analyzeMusicTimeline: (projectId: string, trackId?: string) =>
    request<MusicStudioWorkspaceData>(
      `/api/v1/projects/${projectId}/music-studio/analyze-timeline${trackId ? `?track_id=${encodeURIComponent(trackId)}` : ''}`,
      { method: 'POST' },
    ),

  updateMusicTimeline: (
    projectId: string,
    payload: {
      timing_source: 'UNSYNCED' | 'AUDIO_ANALYSIS_DRAFT' | 'USER_EDITED' | 'PROVIDER_SYNCED';
      estimated_bpm?: number | null;
      beat_markers_sec?: number[];
      lyrics_timings?: LyricLineTimingItem[];
      hybrid_segments?: HybridSegmentItem[];
    },
  ) =>
    request<MusicStudioWorkspaceData>(`/api/v1/projects/${projectId}/music-studio/timeline`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  syncMusicToRemotion: (projectId: string) =>
    request<RemotionCompositionRecord>(`/api/v1/projects/${projectId}/music-studio/sync-to-remotion`, {
      method: 'POST',
    }),

  buildManualMusicHandoff: (projectId: string) =>
    request<ManualMusicHandoffData>(`/api/v1/projects/${projectId}/music-studio/build-handoff`, {
      method: 'POST',
    }),

  pasteStructuredLyrics: (
    projectId: string,
    payload: { title?: string; raw_lyrics_text: string; music_prompt?: string },
  ) =>
    request<SongProjectData>(`/api/v1/projects/${projectId}/music-studio/paste-lyrics`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // M10 Antigravity AI Filmmaking Pipeline
  generateVideoMd: (referenceId: string) =>
    request<VideoMdData>(`/api/v1/references/${referenceId}/video-md`, { method: 'POST' }),

  listStyleBlueprints: (collectionId?: string) =>
    request<StyleBlueprintData[]>(
      `/api/v1/style-blueprints${collectionId ? `?collection_id=${encodeURIComponent(collectionId)}` : ''}`,
    ),

  createStyleBlueprint: (payload: {
    title: string;
    collection_id?: string | null;
    source_reference_ids?: string[];
    blueprint?: StyleBlueprintSpecData;
    markdown_override?: string;
  }) =>
    request<StyleBlueprintData>('/api/v1/style-blueprints', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateStyleBlueprint: (
    blueprintId: string,
    payload: {
      title?: string;
      blueprint?: StyleBlueprintSpecData;
      markdown_content?: string;
      change_note?: string;
      restore_version_no?: number;
    },
  ) =>
    request<StyleBlueprintData>(`/api/v1/style-blueprints/${blueprintId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  approveStyleBlueprint: (blueprintId: string, userNote?: string) =>
    request<StyleBlueprintData>(`/api/v1/style-blueprints/${blueprintId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ user_note: userNote ?? null }),
    }),

  getCaptionTrack: (projectId: string) =>
    request<CaptionTrackData | null>(`/api/v1/projects/${projectId}/captions`),

  buildCaptionTrack: (
    projectId: string,
    payload: {
      title?: string;
      transcript_text?: string;
      preset?: 'TIKTOK_BOLD_POP' | 'CINEMATIC_CLEAN' | 'NEON_KARAOKE';
      grouping_mode?: 'SEMANTIC_PHRASE' | 'GROUP_1_3_WORDS' | 'SENTENCE';
      words_per_group?: number;
      highlighted_keywords?: string[];
      total_duration_sec?: number;
      approve_transcript?: boolean;
    },
  ) =>
    request<CaptionTrackData>(`/api/v1/projects/${projectId}/captions/build`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateCaptionTrack: (
    projectId: string,
    payload: {
      title?: string;
      preset?: 'TIKTOK_BOLD_POP' | 'CINEMATIC_CLEAN' | 'NEON_KARAOKE';
      grouping_mode?: 'SEMANTIC_PHRASE' | 'GROUP_1_3_WORDS' | 'SENTENCE';
      timing_source?: 'PROVIDER_SYNCED' | 'AUDIO_ANALYSIS_DRAFT' | 'USER_EDITED';
      highlighted_keywords?: string[];
      words?: CaptionWordData[];
      groups?: Array<{
        group_index: number;
        start_sec: number;
        end_sec: number;
        text: string;
        words: CaptionWordData[];
        line_break_after?: number[];
      }>;
      style?: {
        position?: 'TOP' | 'CENTER' | 'LOWER_THIRD' | 'BOTTOM';
        font_family?: 'BE_VIETNAM_PRO' | 'SYSTEM_SANS';
        font_size?: number;
        max_chars_per_line?: number;
        max_lines?: number;
        entry_effect?: 'NONE' | 'FADE' | 'SLIDE_UP' | 'POP' | 'TYPEWRITER';
      };
      approve_transcript?: boolean;
      approve_proofread?: boolean;
    },
  ) =>
    request<CaptionTrackData>(`/api/v1/projects/${projectId}/captions`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  auditStoryboardQuality: (projectId: string) =>
    request<StoryboardQualityAuditData>(`/api/v1/projects/${projectId}/filmmaking/storyboard-audit`, {
      method: 'POST',
    }),

  reviewFilmmakingScene: (
    projectId: string,
    sceneId: string,
    payload: {
      review_status?: 'PENDING' | 'APPROVED' | 'NEEDS_REVISION';
      camera_shot_type?: string;
      character_pose?: string;
      environment_preset?: string;
      action_summary?: string;
      regenerate_variation?: boolean;
    },
  ) =>
    request<Record<string, unknown>>(
      `/api/v1/projects/${projectId}/filmmaking/scenes/${sceneId}/review`,
      { method: 'PATCH', body: JSON.stringify(payload) },
    ),

  renderSingleScenePreview: (projectId: string, sceneId: string, fps = 15) =>
    request<ScenePreviewData>(
      `/api/v1/projects/${projectId}/filmmaking/scenes/${sceneId}/preview?fps=${fps}`,
      { method: 'POST' },
    ),

  generateContactSheet: (projectId: string) =>
    request<ContactSheetData>(`/api/v1/projects/${projectId}/filmmaking/contact-sheet`, {
      method: 'POST',
    }),

  getHardwareProfile: () => request<HardwareProfileData>('/api/v1/filmmaking/hardware-profile'),

  getProjectQaCheck: (projectId: string) =>
    request<RenderQAReportData>(`/api/v1/projects/${projectId}/filmmaking/qa-check`),

  executeDualFilmmakingRender: (
    projectId: string,
    payload: {
      title?: string;
      preset_key: 'PREVIEW_540P' | 'TIKTOK_1080P' | 'YOUTUBE_1080P' | 'HIGH_VERTICAL_1440P';
      fps: 15 | 24 | 30 | 60;
      production_mode?: ProductionModeType;
      render_clean_master?: boolean;
      render_captioned_final?: boolean;
      confirm_high_res_on_igpu?: boolean;
      allow_unproofread_captions?: boolean;
    },
  ) =>
    request<DualRenderResultData>(`/api/v1/projects/${projectId}/filmmaking/dual-render`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // M10.3: Flat Vector Music Video Engine
  getFlatVectorCatalog: () =>
    request<FlatVectorCatalogData>('/api/v1/filmmaking/flat-vector/catalog'),

  generateFlatVectorComposition: (
    projectId: string,
    payload: {
      topic?: string;
      aspect_ratio?: '16:9' | '9:16';
      fps?: 30 | 60;
      bpm?: number;
      style_blueprint_id?: string | null;
      motif_asset?: string;
      palette_cycle?: string[];
    },
  ) =>
    request<RemotionCompositionRecord>(`/api/v1/projects/${projectId}/flat-vector/generate-composition`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  saveFlatVectorStylePreset: (
    projectId: string,
    payload: {
      title: string;
      description?: string;
      color_presets?: string[];
      typography_presets?: string[];
      asset_collection?: string[];
      animation_presets?: string[];
      scene_templates?: string[];
      transition_presets?: string[];
      music_sync_settings?: Record<string, unknown>;
      approve_immediately?: boolean;
    },
  ) =>
    request<Record<string, unknown>>(`/api/v1/projects/${projectId}/flat-vector/save-style-preset`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  renderFlatVectorDualAspect: (
    projectId: string,
    payload: {
      title?: string;
      fps?: 15 | 24 | 30;
      render_preview_first?: boolean;
      render_horizontal_16_9?: boolean;
      render_vertical_9_16?: boolean;
      style_blueprint_id?: string | null;
    },
  ) =>
    request<FlatVectorDualAspectRenderData>(`/api/v1/projects/${projectId}/flat-vector/render-dual-aspect`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // M10.4: Advanced Visual Quality & Diversity Engine
  getVisualDiversityCatalog: () =>
    request<VisualDiversityCatalogData>('/api/v1/visual-engine/catalog'),

  generateVisualCreativeBrief: (
    projectId: string,
    payload: Record<string, unknown>,
  ) =>
    request<VisualCreativeBriefData>(`/api/v1/visual-engine/projects/${projectId}/creative-brief`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listVisualCreativeBriefs: (projectId: string) =>
    request<VisualCreativeBriefData[]>(`/api/v1/visual-engine/projects/${projectId}/creative-briefs`),

  approveVisualCreativeBrief: (
    projectId: string,
    briefId: string,
    lookDev?: LookDevSpecData,
  ) =>
    request<VisualCreativeBriefData>(
      `/api/v1/visual-engine/projects/${projectId}/creative-briefs/${briefId}/approve`,
      { method: 'POST', body: JSON.stringify(lookDev ?? null) },
    ),

  upsertCharacterBibleM104: (projectId: string, payload: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/api/v1/visual-engine/projects/${projectId}/character-bible`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  upsertEnvironmentBibleM104: (projectId: string, payload: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/api/v1/visual-engine/projects/${projectId}/environment-bible`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateKeyframeCandidatesM104: (projectId: string, payload: Record<string, unknown>) =>
    request<KeyframeCompareData>(`/api/v1/visual-engine/projects/${projectId}/keyframes/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  importManualKeyframeM104: async (
    projectId: string,
    file: File,
    styleKey: string,
    assetCategory = 'ILLUSTRATION',
    prompt = '',
  ): Promise<KeyframeCandidateData> => {
    const form = new FormData();
    form.append('file', file);
    form.append('style_key', styleKey);
    form.append('asset_category', assetCategory);
    form.append('prompt', prompt);
    const res = await fetch(`/api/v1/visual-engine/projects/${projectId}/keyframes/import-manual`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as KeyframeCandidateData;
  },

  compareKeyframeCandidatesM104: (projectId: string) =>
    request<KeyframeCompareData>(`/api/v1/visual-engine/projects/${projectId}/keyframes/compare`),

  decideKeyframeCandidateM104: (
    projectId: string,
    candidateId: string,
    decision: 'APPROVE' | 'REJECT' | 'REVISE',
    revisionNote?: string,
  ) =>
    request<KeyframeCandidateData>(
      `/api/v1/visual-engine/projects/${projectId}/keyframes/${candidateId}/decide`,
      { method: 'POST', body: JSON.stringify({ decision, revision_note: revisionNote ?? null }) },
    ),

  getShotDiversityReport: (projectId: string) =>
    request<ShotDiversityReportData>(`/api/v1/visual-engine/projects/${projectId}/shot-diversity-report`),

  runVisualQA: (projectId: string) =>
    request<VisualQAReportData>(`/api/v1/visual-engine/projects/${projectId}/visual-qa`, { method: 'POST' }),

  buildMultistyleShowcase: (projectId: string, payload: Record<string, unknown>) =>
    request<RemotionCompositionRecord>(`/api/v1/visual-engine/projects/${projectId}/showcase/build`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  renderMultistyleVideo: (projectId: string, payload: Record<string, unknown>) =>
    request<Record<string, unknown>>(`/api/v1/visual-engine/projects/${projectId}/showcase/render`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // M11.1: EXPLAINER_2D Production Engine
  getExplainer2DCatalog: () =>
    request<Explainer2DCatalogData>('/api/v1/explainer-2d/catalog'),

  generateExplainer2D: (projectId: string, payload: Record<string, unknown>) =>
    request<RemotionCompositionRecord>(`/api/v1/explainer-2d/projects/${projectId}/generate`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  patchExplainer2DScene: (projectId: string, sceneId: string, payload: Record<string, unknown>) =>
    request<RemotionCompositionRecord>(`/api/v1/explainer-2d/projects/${projectId}/scenes/${sceneId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  renderExplainer2D: (projectId: string, payload: Record<string, unknown>) =>
    request<Explainer2DRenderResultData>(`/api/v1/explainer-2d/projects/${projectId}/render`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Free Creative Asset Studio (Image Import + Metadata + Inkscape SVG / Krita + Character & Environment)
  getCreativeAssetWorkspace: (projectId: string, role?: string) =>
    request<CreativeAssetStudioWorkspaceData>(
      `/api/v1/creative-assets/projects/${projectId}/workspace${role ? `?role=${encodeURIComponent(role)}` : ''}`,
    ),

  buildCreativeImagePrompt: (projectId: string, payload: Record<string, unknown>) =>
    request<ImagePromptBuildResponse>(`/api/v1/creative-assets/projects/${projectId}/prompt`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  importCreativeAsset: async (
    projectId: string,
    file: File,
    fields: Record<string, string>,
  ): Promise<CreativeAssetItem> => {
    const form = new FormData();
    form.append('file', file);
    Object.entries(fields).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') form.append(k, v);
    });
    const res = await fetch(`/api/v1/creative-assets/projects/${projectId}/import`, {
      method: 'POST',
      body: form,
    });
    const text = await res.text();
    const parsed = text ? JSON.parse(text) : null;
    if (!res.ok) throw new ApiClientError(res.status, (parsed ?? {}) as ApiErrorPayload);
    return parsed as CreativeAssetItem;
  },

  generateProgrammaticSvgCharacter: (projectId: string, payload: Record<string, unknown>) =>
    request<CreativeAssetItem>(`/api/v1/creative-assets/projects/${projectId}/svg-character`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  patchCreativeAssetMetadata: (creativeAssetId: string, payload: Record<string, unknown>) =>
    request<CreativeAssetItem>(`/api/v1/creative-assets/${creativeAssetId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  editSvgAssetColors: (creativeAssetId: string, colorReplacements: Record<string, string>) =>
    request<CreativeAssetItem>(`/api/v1/creative-assets/${creativeAssetId}/svg-edit-colors`, {
      method: 'POST',
      body: JSON.stringify({ color_replacements: colorReplacements }),
    }),

  exportSvgToTransparentPng: (creativeAssetId: string, width = 1024, height = 1024) =>
    request<CreativeAssetItem>(`/api/v1/creative-assets/${creativeAssetId}/export-transparent-png`, {
      method: 'POST',
      body: JSON.stringify({ width, height }),
    }),

  removeBackdropFreeLocal: (creativeAssetId: string, tolerance = 32) =>
    request<CreativeAssetItem>(`/api/v1/creative-assets/${creativeAssetId}/remove-backdrop-free`, {
      method: 'POST',
      body: JSON.stringify({ tolerance }),
    }),

  bindApprovedEnvironmentToScene: (projectId: string, creativeAssetId: string, sceneId: string) =>
    request<CreativeAssetItem>(`/api/v1/creative-assets/projects/${projectId}/bind-environment`, {
      method: 'POST',
      body: JSON.stringify({ creative_asset_id: creativeAssetId, scene_id: sceneId }),
    }),

  // Vietnamese Local Voice Studio (Isolated CPU TTS Sidecar + FFmpeg + Audio QA + Audacity Handoff)
  getVoiceStudioWorkspace: (projectId: string) =>
    request<VoiceStudioWorkspaceData>(`/api/v1/voice-studio/projects/${projectId}/workspace`),

  synthesizeVietnameseVoiceLocal: (projectId: string, payload: Record<string, unknown>) =>
    request<VoiceTrackItemData>(`/api/v1/voice-studio/projects/${projectId}/synthesize`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  processVoiceTrack: (trackId: string, payload: Record<string, unknown>) =>
    request<VoiceTrackItemData>(`/api/v1/voice-studio/tracks/${trackId}/process`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  reviewVoiceTrackQA: (trackId: string, pronunciationStatus: 'PENDING_REVIEW' | 'APPROVED' | 'NEEDS_EDIT', reviewNote?: string) =>
    request<VoiceTrackItemData>(`/api/v1/voice-studio/tracks/${trackId}/qa`, {
      method: 'POST',
      body: JSON.stringify({ pronunciation_status: pronunciationStatus, review_note: reviewNote ?? null }),
    }),

  getAudacityHandoff: (trackId: string) =>
    request<{ local_wav_path: string; instructions_vi: string; audacity_official_url: string }>(
      `/api/v1/voice-studio/tracks/${trackId}/audacity-handoff`,
    ),

  // H2-H7: Vietnamese Horror Production Pipeline
  generateLocalHorrorScreenplay: (
    projectId: string,
    storyId: string,
    payload?: { target_duration_sec?: number; target_scenes?: number; update_story_bible?: boolean },
  ) =>
    request<HorrorScreenplayGenerateData>(
      `/api/v1/films/${projectId}/stories/${storyId}/generate-screenplay`,
      { method: 'POST', body: JSON.stringify(payload ?? {}) },
    ),

  breakdownHorrorStoryboard: (
    projectId: string,
    storyId: string,
    payload?: { screenplay_version_id?: string | null; target_shots?: number; replace_existing_drafts?: boolean },
  ) =>
    request<HorrorStoryboardBreakdownData>(
      `/api/v1/films/${projectId}/stories/${storyId}/breakdown-storyboard`,
      { method: 'POST', body: JSON.stringify(payload ?? {}) },
    ),

  listHorrorEnvironments: (projectId?: string) =>
    request<HorrorEnvironmentItem[]>(
      `/api/v1/horror/environments${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''}`,
    ),

  createHorrorEnvironment: (payload: {
    project_id?: string | null;
    name: string;
    category: string;
    description?: string;
    lighting?: string;
    time_of_day?: string;
  }) =>
    request<HorrorEnvironmentItem>('/api/v1/horror/environments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateHorrorEnvironmentImage: (
    envId: string,
    payload?: { width?: number; height?: number; steps?: number; seed?: number | null; prompt_override?: string | null },
  ) =>
    request<HorrorEnvironmentItem>(`/api/v1/horror/environments/${envId}/generate-image`, {
      method: 'POST',
      body: JSON.stringify(payload ?? {}),
    }),

  approveHorrorEnvironment: (envId: string) =>
    request<HorrorEnvironmentItem>(`/api/v1/horror/environments/${envId}/approve`, {
      method: 'POST',
    }),

  listHorrorProps: (projectId?: string) =>
    request<HorrorPropItem[]>(
      `/api/v1/horror/props${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''}`,
    ),

  createHorrorProp: (payload: {
    project_id?: string | null;
    name: string;
    category: string;
    description?: string;
    lighting?: string;
  }) =>
    request<HorrorPropItem>('/api/v1/horror/props', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  generateHorrorPropImage: (
    propId: string,
    payload?: { width?: number; height?: number; steps?: number; seed?: number | null },
  ) =>
    request<HorrorPropItem>(`/api/v1/horror/props/${propId}/generate-image`, {
      method: 'POST',
      body: JSON.stringify(payload ?? {}),
    }),

  listSceneGeneratedImages: (projectId: string, sceneId?: string) =>
    request<SceneGeneratedImageItem[]>(
      `/api/v1/films/${projectId}/scene-images${sceneId ? `?scene_id=${encodeURIComponent(sceneId)}` : ''}`,
    ),

  generateSceneImageLocal: (
    projectId: string,
    sceneId: string,
    payload?: {
      character_ids?: string[];
      environment_id?: string | null;
      prop_ids?: string[];
      width?: number;
      height?: number;
      steps?: number;
      seed?: number | null;
      prompt_override?: string | null;
      wait_for_completion?: boolean;
      auto_approve?: boolean;
    },
  ) =>
    request<SceneGeneratedImageItem>(`/api/v1/films/${projectId}/scenes/${sceneId}/generate-image`, {
      method: 'POST',
      body: JSON.stringify(payload ?? {}),
    }),

  approveSceneGeneratedImage: (projectId: string, genId: string) =>
    request<SceneGeneratedImageItem>(`/api/v1/films/${projectId}/scene-images/${genId}/approve`, {
      method: 'POST',
    }),

  prepareHorrorRemotion: (
    projectId: string,
    payload?: { aspect_ratio?: '9:16' | '16:9'; fps?: 30 | 60; preview_mode?: boolean; auto_approve_composition?: boolean },
  ) =>
    request<RemotionCompositionRecord>(`/api/v1/films/${projectId}/horror-production/prepare-remotion`, {
      method: 'POST',
      body: JSON.stringify(payload ?? {}),
    }),

  getBlenderLocalStatus: () => request<BlenderLocalStatusData>('/api/v1/blender-local/status'),

  runHorrorVisualQA: (projectId: string) =>
    request<HorrorFilmVisualQAData>(`/api/v1/horror-skills/projects/${projectId}/visual-qa`, {
      method: 'POST',
    }),
};
