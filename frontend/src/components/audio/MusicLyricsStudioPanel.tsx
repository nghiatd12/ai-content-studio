import { useEffect, useRef, useState } from 'react';
import { api, ApiClientError } from '../../api/client';
import type {
  AudioModeType,
  HybridSegmentItem,
  LyricLineTimingItem,
  LyricSectionItem,
  ManualMusicHandoffData,
  MusicStudioWorkspaceData,
} from '../../types/api';
import { Badge, ErrorBanner, Icon, Panel } from '../ui/Primitives';

interface Props {
  workspace: MusicStudioWorkspaceData;
  onRefresh: () => Promise<void>;
  onSuccess: (msg: string) => void;
  onGoToRemotion: () => void;
  onGoToNarration: () => void;
}

const GENRES = [
  'V-Pop / Modern Pop',
  'Ballad / Acoustic',
  'Lo-Fi Chill / Indie',
  'Synthwave / Cyber Pop',
  'Rap / Hip-Hop Việt',
  'EDM / Dance',
  'Cinematic Orchestral',
  'Rock / Pop-Rock',
];

const VOCAL_STYLES = [
  'Giọng nữ trong trẻo, giàu cảm xúc',
  'Giọng nam trầm ấm, truyền cảm',
  'Song ca nam nữ hòa quyện',
  'Giọng nữ hiện đại, năng lượng cao',
  'Giọng nam Indie mộc mạc',
  'Hợp xướng điện ảnh nhẹ nhàng',
];

const AUDIO_MODE_OPTIONS: Array<{
  id: AudioModeType;
  label: string;
  desc: string;
  icon: string;
}> = [
  {
    id: 'MUSIC_VIDEO',
    label: 'Video ca nhạc',
    desc: 'Lời bài hát + ManualMusicProvider / LocalAudioProvider + nhịp beat & karaoke Remotion.',
    icon: 'music_note',
  },
  {
    id: 'NARRATION',
    label: 'Video thuyết minh',
    desc: 'Thu âm giọng trực tiếp / nhập giọng đọc tiếng Việt + nhạc nền tự giảm âm (ducking).',
    icon: 'record_voice_over',
  },
  {
    id: 'HYBRID',
    label: 'Video kết hợp',
    desc: 'Quản lý nhiều track riêng (giọng hát, giọng đọc, hội thoại, nhạc nền, SFX) & chuyển đổi theo đoạn.',
    icon: 'tune',
  },
];

const TIMING_SOURCE_LABELS: Record<string, { label: string; tone: 'success' | 'warning' | 'secondary' | 'neutral' }> = {
  PROVIDER_SYNCED: { label: 'PROVIDER_SYNCED · Đồng bộ từ nguồn', tone: 'success' },
  USER_EDITED: { label: 'USER_EDITED · Đã chỉnh tay xác nhận', tone: 'success' },
  AUDIO_ANALYSIS_DRAFT: { label: 'AUDIO_ANALYSIS_DRAFT · Bản nháp DSP (cần chỉnh tay)', tone: 'warning' },
  UNSYNCED: { label: 'UNSYNCED · Chưa đồng bộ thời gian', tone: 'neutral' },
};

export function MusicLyricsStudioPanel({
  workspace,
  onRefresh,
  onSuccess,
  onGoToRemotion,
  onGoToNarration,
}: Props) {
  const song = workspace.song_project;
  const policy = workspace.free_only_policy;
  const [title, setTitle] = useState(song.title);
  const [genre, setGenre] = useState(song.genre);
  const [mood, setMood] = useState(song.mood);
  const [vocalStyle, setVocalStyle] = useState(song.vocal_style);
  const [tempoBpm, setTempoBpm] = useState(song.tempo_bpm);
  const [targetDur, setTargetDur] = useState(song.target_duration_sec);
  const [instrumentalOnly, setInstrumentalOnly] = useState(song.instrumental_only);
  const [musicPrompt, setMusicPrompt] = useState(song.music_prompt);
  const [customInst, setCustomInst] = useState('');
  const [sections, setSections] = useState<LyricSectionItem[]>(song.lyrics_sections);

  // Manual Paste & Free Web Handoff state
  const [showPasteBox, setShowPasteBox] = useState(false);
  const [rawPasteText, setRawPasteText] = useState('');
  const [handoffPkg, setHandoffPkg] = useState<ManualMusicHandoffData | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  // Local Audio / Voice Recording state
  const [importRole, setImportRole] = useState('SONG_FULL');
  const [importTitle, setImportTitle] = useState('');
  const [importRights, setImportRights] = useState(
    'Thử nghiệm cá nhân miễn phí / Tài sản tự thu âm hợp pháp',
  );
  const importInputRef = useRef<HTMLInputElement | null>(null);
  const [recording, setRecording] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);

  // Interactive Music Timeline & Preview sync state
  const [timings, setTimings] = useState<LyricLineTimingItem[]>(song.timeline.lyrics_timings);
  const [hybridSegments, setHybridSegments] = useState<HybridSegmentItem[]>(
    song.timeline.hybrid_segments,
  );
  const [previewTimeSec, setPreviewTimeSec] = useState(0);
  const [dragging, setDragging] = useState<{
    idx: number;
    edge: 'start' | 'end' | 'move';
    originX: number;
    origStart: number;
    origEnd: number;
  } | null>(null);
  const timelineBarRef = useRef<HTMLDivElement | null>(null);
  const previewAudioRef = useRef<HTMLAudioElement | null>(null);

  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const sp = workspace.song_project;
    setTitle(sp.title);
    setGenre(sp.genre);
    setMood(sp.mood);
    setVocalStyle(sp.vocal_style);
    setTempoBpm(sp.tempo_bpm);
    setTargetDur(sp.target_duration_sec);
    setInstrumentalOnly(sp.instrumental_only);
    setMusicPrompt(sp.music_prompt);
    setSections(sp.lyrics_sections);
    setTimings(sp.timeline.lyrics_timings);
    setHybridSegments(sp.timeline.hybrid_segments);
  }, [workspace]);

  const timeline = song.timeline;
  const durationSec = Math.max(1, (timeline.duration_ms ?? 0) / 1000);
  const selectedTrack = workspace.audio_tracks.find((t) => t.id === song.selected_song_track_id) ?? workspace.audio_tracks[0] ?? null;

  // Drag handler for interactive Music Timeline lyrics bars
  useEffect(() => {
    if (!dragging) return;
    const onMove = (ev: MouseEvent) => {
      const box = timelineBarRef.current?.getBoundingClientRect();
      if (!box || box.width <= 0) return;
      const dxSec = ((ev.clientX - dragging.originX) / box.width) * durationSec;
      setTimings((prev) =>
        prev.map((item, idx) => {
          if (idx !== dragging.idx) return item;
          if (dragging.edge === 'start') {
            const nextStart = Math.max(0, Math.min(item.end_sec - 0.3, dragging.origStart + dxSec));
            return { ...item, start_sec: Number(nextStart.toFixed(2)) };
          }
          if (dragging.edge === 'end') {
            const nextEnd = Math.min(durationSec, Math.max(item.start_sec + 0.3, dragging.origEnd + dxSec));
            return { ...item, end_sec: Number(nextEnd.toFixed(2)) };
          }
          const span = dragging.origEnd - dragging.origStart;
          const nextStart = Math.max(0, Math.min(durationSec - span, dragging.origStart + dxSec));
          return {
            ...item,
            start_sec: Number(nextStart.toFixed(2)),
            end_sec: Number((nextStart + span).toFixed(2)),
          };
        }),
      );
    };
    const onUp = () => setDragging(null);
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
  }, [dragging, durationSec]);

  const copyText = async (key: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleSwitchAudioMode = async (mode: AudioModeType) => {
    setBusy(`mode_${mode}`);
    setError(null);
    try {
      await api.updateProjectAudioMode(workspace.project_id, mode);
      await onRefresh();
      onSuccess(`Đã chuyển chế độ âm thanh sang: ${AUDIO_MODE_OPTIONS.find((m) => m.id === mode)?.label ?? mode}.`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể đổi chế độ âm thanh.');
    } finally {
      setBusy(null);
    }
  };

  const handleGenerateLyrics = async () => {
    setBusy('gen_lyrics');
    setError(null);
    try {
      await api.generateSongLyrics(workspace.project_id, {
        theme: title || workspace.project_title,
        genre,
        mood,
        vocal_style: vocalStyle,
        tempo_bpm: tempoBpm,
        target_duration_sec: targetDur,
        instrumental_only: instrumentalOnly,
        custom_instruction: customInst.trim() || undefined,
      });
      await onRefresh();
      onSuccess('Gemini (Free Tier) đã sáng tác lời bài hát tiếng Việt nguyên bản mới.');
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? `${err.message} (Bạn có thể bấm "Tạo gói Handoff & Google AI Studio" để copy prompt miễn phí rồi dán lời vào app.)`
          : 'Không thể gọi Gemini sáng tác lời.',
      );
    } finally {
      setBusy(null);
    }
  };

  const handlePasteLyrics = async () => {
    if (!rawPasteText.trim()) return;
    setBusy('paste_lyrics');
    setError(null);
    try {
      await api.pasteStructuredLyrics(workspace.project_id, {
        title: title.trim() || undefined,
        raw_lyrics_text: rawPasteText,
        music_prompt: musicPrompt.trim() || undefined,
      });
      setRawPasteText('');
      setShowPasteBox(false);
      await onRefresh();
      onSuccess('Đã tách cấu trúc lời bài hát dán vào (FREE_LOCAL).');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể phân tích lời bài hát đã dán.');
    } finally {
      setBusy(null);
    }
  };

  const handleBuildHandoff = async () => {
    setBusy('handoff');
    setError(null);
    try {
      await api.updateSongLyrics(workspace.project_id, {
        title,
        genre,
        mood,
        vocal_style: vocalStyle,
        tempo_bpm: tempoBpm,
        target_duration_sec: targetDur,
        instrumental_only: instrumentalOnly,
        music_prompt: musicPrompt,
        sections,
      });
      const pkg = await api.buildManualMusicHandoff(workspace.project_id);
      setHandoffPkg(pkg);
      onSuccess('Đã tạo gói Handoff miễn phí (FREE_WEB_MANUAL) gồm Music Prompt, Phối khí & Prompt Google AI Studio.');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể tạo gói Handoff.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveLyrics = async () => {
    setBusy('save_lyrics');
    setError(null);
    try {
      await api.updateSongLyrics(workspace.project_id, {
        title,
        genre,
        mood,
        vocal_style: vocalStyle,
        tempo_bpm: tempoBpm,
        target_duration_sec: targetDur,
        instrumental_only: instrumentalOnly,
        music_prompt: musicPrompt,
        sections,
      });
      await onRefresh();
      onSuccess('Đã lưu lời bài hát & cấu hình âm nhạc (FREE_LOCAL).');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu lời bài hát.');
    } finally {
      setBusy(null);
    }
  };

  const handleApproveLyrics = async () => {
    setBusy('approve_lyrics');
    setError(null);
    try {
      await api.updateSongLyrics(workspace.project_id, {
        title,
        genre,
        mood,
        vocal_style: vocalStyle,
        tempo_bpm: tempoBpm,
        target_duration_sec: targetDur,
        instrumental_only: instrumentalOnly,
        music_prompt: musicPrompt,
        sections,
      });
      await api.approveSongLyrics(workspace.project_id, 'Duyệt lời bài hát nguyên bản');
      await onRefresh();
      onSuccess('Đã phê duyệt lời bài hát!');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể phê duyệt lời bài hát.');
    } finally {
      setBusy(null);
    }
  };

  const handleImportAudioFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    setBusy('import_music');
    setError(null);
    try {
      await api.importSongAudio(workspace.project_id, file, {
        audio_role: importRole,
        title: importTitle.trim() || undefined,
        rights_note: importRights.trim(),
      });
      setImportTitle('');
      await onRefresh();
      onSuccess(`Đã nhập "${file.name}" (FREE_LOCAL) và phân tích Waveform + Beat bằng FFprobe/Librosa!`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể nhập tệp âm thanh.');
    } finally {
      setBusy(null);
    }
  };

  const handleToggleMicRecording = async () => {
    if (recording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setRecording(false);
      return;
    }
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      recordedChunksRef.current = [];
      const mr = new MediaRecorder(stream);
      mr.ondataavailable = (ev) => {
        if (ev.data.size > 0) recordedChunksRef.current.push(ev.data);
      };
      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(recordedChunksRef.current, { type: 'audio/webm' });
        const file = new File([blob], `voice_recording_${Date.now()}.ogg`, { type: 'audio/ogg' });
        setBusy('upload_rec');
        try {
          await api.importSongAudio(workspace.project_id, file, {
            audio_role: workspace.audio_mode === 'MUSIC_VIDEO' ? 'SONG_VOCAL' : 'VOICEOVER',
            title: `Bản thu âm micro (${new Date().toLocaleTimeString('vi-VN')})`,
            rights_note: 'Bản thu âm trực tiếp bởi chính người dùng (FREE_LOCAL)',
          });
          await onRefresh();
          onSuccess('Đã lưu bản thu âm micro cục bộ và phân tích sóng âm!');
        } catch (err) {
          setError(err instanceof ApiClientError ? err.message : 'Không thể lưu bản thu âm.');
        } finally {
          setBusy(null);
        }
      };
      mediaRecorderRef.current = mr;
      mr.start();
      setRecording(true);
    } catch {
      setError('Không thể truy cập microphone trình duyệt. Bạn có thể tải tệp thu âm WAV/MP3 từ máy.');
    }
  };

  const handleApproveMusic = async (trackId?: string) => {
    setBusy('approve_music');
    setError(null);
    try {
      await api.approveSongMusic(workspace.project_id, trackId, 'Duyệt bản nhạc cục bộ trước khi dựng video');
      await onRefresh();
      onSuccess('Đã phê duyệt bản âm thanh!');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể phê duyệt bản âm thanh.');
    } finally {
      setBusy(null);
    }
  };

  const handleAnalyzeTimeline = async (trackId?: string) => {
    setBusy('analyze');
    setError(null);
    try {
      await api.analyzeMusicTimeline(workspace.project_id, trackId);
      await onRefresh();
      onSuccess('Đã phân tích sóng âm, onset, beat markers & phân đoạn bằng FFprobe + Librosa (FREE_LOCAL).');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể phân tích âm thanh.');
    } finally {
      setBusy(null);
    }
  };

  const handleSaveTimeline = async () => {
    setBusy('save_timeline');
    setError(null);
    try {
      await api.updateMusicTimeline(workspace.project_id, {
        timing_source: 'USER_EDITED',
        lyrics_timings: timings,
        hybrid_segments: hybridSegments,
      });
      await onRefresh();
      onSuccess('Đã lưu timestamp chỉnh tay (USER_EDITED).');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể lưu timeline.');
    } finally {
      setBusy(null);
    }
  };

  const handleSyncToRemotion = async () => {
    setBusy('sync_remotion');
    setError(null);
    try {
      await api.syncMusicToRemotion(workspace.project_id);
      await onRefresh();
      onSuccess('Đã đồng bộ nhạc, sóng âm, beat markers & karaoke lời hát sang Remotion Studio (FREE_LOCAL)!');
      onGoToRemotion();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'Không thể đồng bộ sang Remotion.');
    } finally {
      setBusy(null);
    }
  };

  const seekPreviewTo = (sec: number) => {
    if (previewAudioRef.current) {
      previewAudioRef.current.currentTime = Math.max(0, sec);
      void previewAudioRef.current.play();
    }
    setPreviewTimeSec(sec);
  };

  const timingMeta = TIMING_SOURCE_LABELS[timeline.timing_source] ?? TIMING_SOURCE_LABELS.UNSYNCED;
  const activePreviewCue = timings.find(
    (c) => previewTimeSec >= c.start_sec && previewTimeSec <= c.end_sec,
  );

  return (
    <div className="flex flex-col gap-gutter-xl">
      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      {/* 1. FREE_ONLY Policy Header & 3 Audio Modes */}
      <Panel className="p-gutter-lg flex flex-col gap-4 border-success/40">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-col gap-1">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="success">
                AUDIO_MODE={policy.audio_mode} · FREE_ONLY
              </Badge>
              <Badge tone="secondary">FREE_LOCAL & FREE_WEB_MANUAL</Badge>
              <Badge tone="warning">PAID_DISABLED ({workspace.disabled_paid_providers.length} API trả phí đã khóa)</Badge>
              <Badge tone={song.lyrics_approval_status === 'APPROVED' ? 'success' : 'neutral'}>
                Lời: {song.lyrics_approval_status === 'APPROVED' ? 'Đã duyệt' : 'Nháp'}
              </Badge>
              <Badge tone={song.music_approval_status === 'APPROVED' ? 'success' : 'neutral'}>
                Nhạc: {song.music_approval_status === 'APPROVED' ? 'Đã duyệt' : 'Chưa duyệt'}
              </Badge>
            </div>
            <h2 className="font-headline text-title-lg text-on-panel">
              Studio Âm thanh Miễn phí — Giọng hát, Thuyết minh & Music Timeline
            </h2>
            <p className="font-mono text-mono-xs text-on-surface-muted">
              ALLOW_PAID_PROVIDERS={String(policy.allow_paid_providers)} · ALLOW_PAID_API_CALLS=
              {String(policy.allow_paid_api_calls)} · ENABLE_AUTO_BILLING={String(policy.enable_auto_billing)}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {workspace.audio_mode !== 'MUSIC_VIDEO' && (
              <button
                type="button"
                onClick={onGoToNarration}
                className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface"
              >
                <Icon name="record_voice_over" className="text-[17px]" />
                <span>Mở Render FFmpeg (M7)</span>
              </button>
            )}
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleSyncToRemotion}
              className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90 disabled:opacity-50"
            >
              <Icon name="animation" className="text-[18px]" />
              <span>{busy === 'sync_remotion' ? 'Đang đồng bộ...' : 'Đồng bộ sang Remotion →'}</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {AUDIO_MODE_OPTIONS.map((opt) => {
            const active = workspace.audio_mode === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                disabled={busy !== null}
                onClick={() => handleSwitchAudioMode(opt.id)}
                className={`text-left p-3 rounded-md border transition-colors flex flex-col gap-1 ${
                  active
                    ? 'bg-primary/15 border-primary text-on-surface'
                    : 'bg-elevated/60 border-border text-on-surface-muted hover:border-primary/50'
                }`}
              >
                <div className="flex items-center gap-2">
                  <Icon name={opt.icon} className={`text-[19px] ${active ? 'text-primary' : 'text-on-surface-muted'}`} />
                  <span className="font-label text-label-md text-on-surface">{opt.label}</span>
                </div>
                <span className="font-body text-body-xs text-on-surface-muted">{opt.desc}</span>
              </button>
            );
          })}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-body-xs font-body">
          <div className="p-2.5 rounded bg-elevated border border-border text-on-surface-muted">
            <strong className="text-secondary">Chính sách tách giọng hát / đọc:</strong>{' '}
            {workspace.tts_separation_notice}
          </div>
          <div className="p-2.5 rounded bg-elevated border border-border text-on-surface-muted">
            <strong className="text-success">Bản quyền & Free Tier:</strong>{' '}
            {workspace.copyright_notice}
          </div>
        </div>
      </Panel>

      {/* 2. Lyrics Editor (Left 7) + Active Free Providers & Local Import/Recording (Right 5) */}
      <div className="grid grid-cols-12 gap-gutter-xl items-start">
        <Panel className="col-span-12 xl:col-span-7 p-gutter-lg flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-headline text-title-md text-on-panel">
                1. Trình biên tập lời bài hát (v{song.version_no})
              </h3>
              <p className="font-body text-body-xs text-on-surface-muted">
                Hỗ trợ Gemini Free Tier, sao chép prompt sang Google AI Studio hoặc nhập/dán lời thủ công theo cấu trúc Intro/Verse/Chorus/Bridge/Outro.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleGenerateLyrics}
                className="inline-flex items-center gap-1 h-8 px-3 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-xs hover:opacity-90 disabled:opacity-50"
              >
                <Icon name="auto_awesome" className="text-[15px]" />
                <span>{busy === 'gen_lyrics' ? 'Đang viết...' : 'Gemini Free Tier'}</span>
              </button>
              <button
                type="button"
                onClick={() => setShowPasteBox((v) => !v)}
                className="inline-flex items-center gap-1 h-8 px-3 rounded bg-elevated border border-border hover:border-primary font-label text-label-xs text-on-surface"
              >
                <Icon name="content_paste" className="text-[15px]" />
                <span>Dán lời từ ngoài</span>
              </button>
            </div>
          </div>

          {showPasteBox && (
            <div className="p-3 rounded bg-elevated border border-primary/50 flex flex-col gap-2">
              <span className="font-label text-label-xs text-on-surface">
                Dán lời bài hát tự viết hoặc sao chép từ Google AI Studio (dùng nhãn [Intro], [Verse 1], [Pre-Chorus], [Chorus], [Bridge], [Outro]):
              </span>
              <textarea
                rows={6}
                placeholder={'[Intro]\n...\n[Verse 1]\nCâu 1...\n[Chorus]\nĐiệp khúc...'}
                value={rawPasteText}
                onChange={(e) => setRawPasteText(e.target.value)}
                className="w-full p-2.5 rounded bg-background border border-border font-body text-body-sm text-on-surface"
              />
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowPasteBox(false)}
                  className="h-8 px-3 rounded bg-background border border-border font-label text-label-xs text-on-surface-muted"
                >
                  Đóng
                </button>
                <button
                  type="button"
                  disabled={busy !== null || !rawPasteText.trim()}
                  onClick={handlePasteLyrics}
                  className="h-8 px-3.5 rounded bg-primary text-on-primary font-label text-label-xs disabled:opacity-50"
                >
                  Tách cấu trúc & Lưu lời (FREE_LOCAL)
                </button>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">Tên bài hát</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">Thể loại nhạc</label>
              <select
                value={genre}
                onChange={(e) => setGenre(e.target.value)}
                className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-sm text-on-surface"
              >
                {GENRES.map((g) => (
                  <option key={g} value={g}>{g}</option>
                ))}
              </select>
            </div>
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">Cảm xúc (Mood)</label>
              <input
                type="text"
                value={mood}
                onChange={(e) => setMood(e.target.value)}
                className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">Giọng hát</label>
              <select
                value={vocalStyle}
                onChange={(e) => setVocalStyle(e.target.value)}
                className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-sm text-on-surface"
              >
                {VOCAL_STYLES.map((v) => (
                  <option key={v} value={v}>{v}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 items-center">
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">Tốc độ (BPM)</label>
              <input
                type="number"
                min={55}
                max={190}
                value={tempoBpm}
                onChange={(e) => setTempoBpm(Number(e.target.value) || 108)}
                className="h-9 px-2.5 rounded bg-background border border-border font-mono text-mono-xs text-on-surface"
              />
            </div>
            <div className="flex flex-col gap-1">
              <label className="font-label text-label-xs text-on-surface-muted">Thời lượng (s)</label>
              <input
                type="number"
                min={15}
                max={300}
                value={targetDur}
                onChange={(e) => setTargetDur(Number(e.target.value) || 45)}
                className="h-9 px-2.5 rounded bg-background border border-border font-mono text-mono-xs text-on-surface"
              />
            </div>
            <label className="col-span-2 inline-flex items-center gap-2 font-body text-body-xs text-on-surface pt-4 cursor-pointer">
              <input
                type="checkbox"
                checked={instrumentalOnly}
                onChange={(e) => setInstrumentalOnly(e.target.checked)}
              />
              <span>Chỉ nhạc không lời (Instrumental)</span>
            </label>
          </div>

          <input
            type="text"
            placeholder="Ghi chú gợi ý thêm (tùy chọn, không nhắc tên nghệ sĩ thật)..."
            value={customInst}
            onChange={(e) => setCustomInst(e.target.value)}
            className="h-9 px-3 rounded bg-background border border-border font-body text-body-sm text-on-surface"
          />

          {/* Structured Sections */}
          <div className="flex flex-col gap-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-label text-label-sm text-on-surface">
                Cấu trúc lời bài hát ({sections.length} đoạn)
              </span>
              <div className="flex flex-wrap gap-1">
                {(['Intro', 'Verse', 'Pre-Chorus', 'Chorus', 'Bridge', 'Outro'] as const).map((lbl) => (
                  <button
                    key={lbl}
                    type="button"
                    onClick={() =>
                      setSections((prev) => [
                        ...prev,
                        { section_id: `sec-${prev.length + 1}`, label: lbl, lines: [''] },
                      ])
                    }
                    className="px-2 py-1 rounded bg-elevated border border-border hover:border-primary font-mono text-[11px] text-on-surface-muted hover:text-on-surface"
                  >
                    + {lbl}
                  </button>
                ))}
              </div>
            </div>

            {sections.length === 0 ? (
              <div className="p-4 rounded bg-background border border-dashed border-border text-center font-body text-body-sm text-on-surface-muted">
                Chưa có lời bài hát. Chọn <strong>Gemini Free Tier</strong>, <strong>Dán lời từ ngoài</strong> hoặc thêm các đoạn <code>Intro / Verse / Chorus / Outro</code> ở trên.
              </div>
            ) : (
              sections.map((sec, sIdx) => (
                <div key={`${sec.section_id}-${sIdx}`} className="p-3 rounded bg-background border border-border flex flex-col gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <input
                      type="text"
                      value={sec.label}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((item, i) => (i === sIdx ? { ...item, label: e.target.value } : item)),
                        )
                      }
                      className="h-8 px-2.5 rounded bg-elevated border border-border font-mono text-mono-xs text-secondary font-semibold"
                    />
                    <button
                      type="button"
                      onClick={() => setSections((prev) => prev.filter((_, i) => i !== sIdx))}
                      className="text-on-surface-muted hover:text-error font-label text-label-xs"
                    >
                      Xóa
                    </button>
                  </div>
                  <textarea
                    rows={Math.max(2, sec.lines.length)}
                    value={sec.lines.join('\n')}
                    onChange={(e) =>
                      setSections((prev) =>
                        prev.map((item, i) =>
                          i === sIdx ? { ...item, lines: e.target.value.split('\n') } : item,
                        ),
                      )
                    }
                    className="w-full p-2.5 rounded bg-elevated/50 border border-border font-body text-body-sm text-on-surface"
                  />
                </div>
              ))
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-border">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleSaveLyrics}
                className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-primary font-label text-label-md text-on-surface"
              >
                <Icon name="save" className="text-[17px]" />
                <span>Lưu lời</span>
              </button>
              <button
                type="button"
                disabled={busy !== null}
                onClick={handleApproveLyrics}
                className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-success-container text-on-success-container border border-success/40 font-label text-label-md"
              >
                <Icon name="verified" className="text-[17px]" />
                <span>Duyệt lời bài hát</span>
              </button>
            </div>
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleBuildHandoff}
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded bg-secondary-container text-on-secondary-container border border-secondary/40 font-label text-label-sm"
            >
              <Icon name="ios_share" className="text-[16px]" />
              <span>Tạo gói Handoff & Phối khí (Miễn phí)</span>
            </button>
          </div>

          {/* ManualMusicProvider Arrangement & Google AI Studio Export Box */}
          {handoffPkg && (
            <div className="p-3.5 rounded bg-elevated border border-secondary/50 flex flex-col gap-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge tone="secondary">{handoffPkg.cost_classification}</Badge>
                  <span className="font-label text-label-sm text-on-surface">
                    Gói ManualMusicProvider & Phối khí
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => copyText('handoff', handoffPkg.export_text)}
                    className="h-7 px-2.5 rounded bg-primary text-on-primary font-label text-label-xs"
                  >
                    {copiedKey === 'handoff' ? 'Đã sao chép!' : 'Sao chép Lời + Prompt nhạc'}
                  </button>
                  <button
                    type="button"
                    onClick={() => copyText('aistudio', handoffPkg.google_ai_studio_lyrics_prompt)}
                    className="h-7 px-2.5 rounded bg-background border border-border font-label text-label-xs text-secondary"
                  >
                    {copiedKey === 'aistudio' ? 'Đã sao chép!' : 'Copy Prompt Google AI Studio'}
                  </button>
                </div>
              </div>
              <p className="font-body text-body-xs text-on-surface-muted">{handoffPkg.arrangement_description}</p>
              <div className="flex flex-wrap gap-1.5">
                {handoffPkg.suggested_instruments.map((inst) => (
                  <Badge key={inst} tone="neutral">{inst}</Badge>
                ))}
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {handoffPkg.external_web_tools.map((tool) => (
                  <a
                    key={tool.url}
                    href={tool.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 h-8 px-3 rounded bg-background border border-border hover:border-secondary font-label text-label-xs text-secondary"
                  >
                    <Icon name="open_in_new" className="text-[14px]" />
                    <span>Mở {tool.name}</span>
                  </a>
                ))}
              </div>
            </div>
          )}
        </Panel>

        {/* Right 5: Free Provider Registry + Local Audio Import + Voice Mic Recorder */}
        <div className="col-span-12 xl:col-span-5 flex flex-col gap-gutter-lg">
          <Panel className="p-gutter-lg flex flex-col gap-4">
            <h3 className="font-headline text-title-md text-on-panel">
              2. Nhà cung cấp Miễn phí & Nhập / Ghi âm cục bộ
            </h3>

            {/* Active Free Providers */}
            <div className="flex flex-col gap-2">
              <span className="font-label text-label-xs uppercase text-success">
                Đang kích hoạt trong FREE_ONLY ({workspace.music_providers.length} Music ·{' '}
                {workspace.narration_providers.filter((p) => p.is_active_in_current_mode).length} Narration)
              </span>
              {workspace.music_providers.map((prov) => (
                <div key={prov.provider_key} className="p-2.5 rounded bg-background border border-success/35 flex flex-col gap-1">
                  <div className="flex flex-wrap items-center justify-between gap-1">
                    <span className="font-label text-label-xs text-on-surface">{prov.display_name}</span>
                    <Badge tone="success">{prov.cost_classification}</Badge>
                  </div>
                  <div className="flex flex-wrap gap-1 font-mono text-[10px]">
                    <Badge tone="neutral">Free: {prov.is_free ? 'Có' : 'Không'}</Badge>
                    <Badge tone="neutral">Sub: {prov.requires_subscription ? 'Có' : 'Không'}</Badge>
                    <Badge tone="neutral">Billing: {prov.requires_api_billing ? 'Có' : 'Không'}</Badge>
                    <Badge tone="neutral">Thương mại: {prov.commercial_usage_allowed ? 'Có' : 'Theo nguồn'}</Badge>
                  </div>
                </div>
              ))}
              {workspace.narration_providers.map((np) => (
                <div
                  key={np.provider_key}
                  className={`p-2.5 rounded bg-background border flex flex-col gap-1 ${
                    np.is_active_in_current_mode ? 'border-secondary/40' : 'border-border opacity-75'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-1">
                    <span className="font-label text-label-xs text-on-surface">{np.display_name}</span>
                    <Badge tone={np.is_active_in_current_mode ? 'secondary' : 'neutral'}>
                      {np.is_active_in_current_mode ? np.cost_classification : 'Chưa cài voice VI'}
                    </Badge>
                  </div>
                  <span className="font-body text-[11px] text-on-surface-muted">{np.notes}</span>
                </div>
              ))}
            </div>

            {/* Local Audio Import (LocalAudioProvider) + Mic Recording (ManualVoiceRecordingProvider) */}
            <div className="p-3 rounded bg-elevated/70 border border-border flex flex-col gap-2.5">
              <span className="font-label text-label-sm text-on-surface">
                Nhập tệp MP3/WAV cục bộ hoặc Ghi âm trực tiếp (FREE_LOCAL)
              </span>
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={importRole}
                  onChange={(e) => setImportRole(e.target.value)}
                  className="h-9 px-2 rounded bg-background border border-border font-body text-body-xs text-on-surface"
                >
                  <option value="SONG_FULL">Bài hát đầy đủ (Nhạc + Hát)</option>
                  <option value="SONG_VOCAL">Bản thu giọng hát (Vocal)</option>
                  <option value="INSTRUMENTAL">Nhạc không lời (Instrumental)</option>
                  <option value="VOICEOVER">Giọng thuyết minh (Voiceover)</option>
                  <option value="DIALOGUE">Hội thoại (Dialogue)</option>
                  <option value="SFX">Hiệu ứng âm thanh (SFX)</option>
                </select>
                <input
                  type="text"
                  placeholder="Tên track (tùy chọn)"
                  value={importTitle}
                  onChange={(e) => setImportTitle(e.target.value)}
                  className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-xs text-on-surface"
                />
              </div>
              <input
                type="text"
                value={importRights}
                onChange={(e) => setImportRights(e.target.value)}
                placeholder="Ghi chú nguồn gốc & quyền sử dụng (bắt buộc)"
                className="h-9 px-2.5 rounded bg-background border border-border font-body text-body-xs text-on-surface"
              />
              <input
                ref={importInputRef}
                type="file"
                accept=".mp3,.wav,.m4a,.aac,.ogg,.flac"
                onChange={handleImportAudioFile}
                className="hidden"
              />
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={busy !== null || !importRights.trim()}
                  onClick={() => importInputRef.current?.click()}
                  className="inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded bg-primary text-on-primary font-label text-label-sm hover:opacity-90 disabled:opacity-50"
                >
                  <Icon name="upload_file" className="text-[17px]" />
                  <span>{busy === 'import_music' ? 'Đang nhập...' : 'Nhập MP3 / WAV'}</span>
                </button>
                <button
                  type="button"
                  disabled={busy !== null}
                  onClick={handleToggleMicRecording}
                  className={`inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded border font-label text-label-sm ${
                    recording
                      ? 'bg-error text-white border-error'
                      : 'bg-background border-border hover:border-secondary text-on-surface'
                  }`}
                >
                  <Icon name={recording ? 'stop_circle' : 'mic'} className="text-[17px]" />
                  <span>{recording ? 'Dừng ghi âm' : 'Ghi âm Micro'}</span>
                </button>
              </div>
            </div>

            {/* Disabled Paid Providers (Locked Architecture Reference) */}
            {workspace.disabled_paid_providers.length > 0 && (
              <div className="p-3 rounded bg-background/80 border border-border flex flex-col gap-2">
                <span className="font-label text-label-xs uppercase text-warning">
                  Nhà cung cấp API trả phí — PAID_DISABLED (Đã khóa trong FREE_ONLY)
                </span>
                {workspace.disabled_paid_providers.map((p) => (
                  <div key={p.provider_key} className="flex items-center justify-between gap-2 text-body-xs">
                    <span className="text-on-surface-muted truncate">{p.display_name}</span>
                    <Badge tone="warning">PAID_DISABLED</Badge>
                  </div>
                ))}
                <span className="font-body text-[11px] text-on-surface-muted">
                  Các provider yêu cầu Paid Billing / Prepaid Credits bị tắt hoàn toàn để đảm bảo không phát sinh chi phí. Cần chuyển sang Paid Mode nếu muốn kích hoạt.
                </span>
              </div>
            )}

            {/* Project Audio Tracks */}
            <div className="flex flex-col gap-2 pt-2 border-t border-border">
              <span className="font-label text-label-sm text-on-surface">
                Các track âm thanh đã nhập ({workspace.audio_tracks.length})
              </span>
              {workspace.audio_tracks.map((tr) => {
                const isSelected = tr.id === song.selected_song_track_id;
                return (
                  <div
                    key={tr.id}
                    className={`p-2.5 rounded border flex flex-col gap-2 ${
                      isSelected ? 'bg-elevated border-success' : 'bg-background border-border'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-1">
                      <div className="flex items-center gap-1.5">
                        <Badge tone="secondary">{tr.audio_role}</Badge>
                        <span className="font-label text-label-xs text-on-surface">{tr.title}</span>
                      </div>
                      <Badge tone={tr.approval_status === 'APPROVED' ? 'success' : 'neutral'}>
                        {tr.approval_status === 'APPROVED' ? 'Đã duyệt' : 'Nháp'}
                      </Badge>
                    </div>
                    <span className="font-mono text-[11px] text-on-surface-muted">
                      {tr.duration_ms ? `${(tr.duration_ms / 1000).toFixed(1)}s` : '--'} ·{' '}
                      {tr.bpm ? `${tr.bpm} BPM` : '-- BPM'} · {tr.beat_markers_sec.length} beats
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      <button
                        type="button"
                        disabled={busy !== null}
                        onClick={() => handleAnalyzeTimeline(tr.id)}
                        className="h-7 px-2.5 rounded bg-elevated border border-border hover:border-secondary font-label text-label-xs text-on-surface"
                      >
                        Phân tích DSP
                      </button>
                      <button
                        type="button"
                        disabled={busy !== null}
                        onClick={() => handleApproveMusic(tr.id)}
                        className="h-7 px-2.5 rounded bg-success-container text-on-success-container border border-success/40 font-label text-label-xs"
                      >
                        Chọn & Duyệt track
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </Panel>
        </div>
      </div>

      {/* 3. Interactive Music Timeline Editor (FFprobe + Librosa DSP Waveform + Draggable Lyrics Bars + Preview Sync) */}
      <Panel className="p-gutter-lg flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-col gap-1">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-headline text-title-md text-on-panel">
                3. Music Timeline Editor — Waveform, Beat Markers & Kéo thả Lyrics Timing
              </h3>
              <Badge tone={timingMeta.tone}>{timingMeta.label}</Badge>
              {timeline.estimated_bpm && (
                <Badge tone="secondary" mono>
                  {timeline.estimated_bpm} BPM · {timeline.beat_markers_sec.length} beats
                </Badge>
              )}
              {timeline.sample_rate && (
                <Badge tone="neutral" mono>
                  {timeline.sample_rate}Hz · {timeline.channels ?? 1}ch · {timeline.audio_codec ?? 'pcm'}
                </Badge>
              )}
            </div>
            <p className="font-body text-body-xs text-on-surface-muted">
              Động cơ phân tích cục bộ: <strong>{timeline.analyzer_engine ?? 'FFmpeg + FFprobe + Librosa'}</strong> (FREE_LOCAL).
              Kéo mép trái/phải từng thanh lời hát để chỉnh giây bắt đầu & kết thúc, hoặc bấm vào thanh để nghe thử đồng bộ ngay.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy !== null || !song.selected_song_track_id}
              onClick={() => handleAnalyzeTimeline()}
              className="inline-flex items-center gap-1.5 h-9 px-3 rounded bg-elevated border border-border hover:border-secondary font-label text-label-md text-on-surface disabled:opacity-50"
            >
              <Icon name="graphic_eq" className="text-[17px]" />
              <span>Phân tích lại DSP</span>
            </button>
            <button
              type="button"
              disabled={busy !== null}
              onClick={handleSaveTimeline}
              className="inline-flex items-center gap-1.5 h-9 px-4 rounded bg-primary text-on-primary font-label text-label-md hover:opacity-90 disabled:opacity-50"
            >
              <Icon name="save" className="text-[17px]" />
              <span>Lưu Timing (USER_EDITED)</span>
            </button>
          </div>
        </div>

        {/* Synchronized Audio Preview Player + Live Active Lyric Display */}
        {selectedTrack?.audio_url && (
          <div className="p-3 rounded bg-elevated border border-border flex flex-col gap-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-label text-label-xs text-secondary">
                Nghe thử đồng bộ lời hát: {selectedTrack.title} ({previewTimeSec.toFixed(2)}s / {durationSec.toFixed(1)}s)
              </span>
              {activePreviewCue && (
                <span className="px-2.5 py-0.5 rounded bg-primary/20 border border-primary/50 font-body text-body-xs text-on-surface">
                  ♪ [{activePreviewCue.section_label}] {activePreviewCue.text}
                </span>
              )}
            </div>
            <audio
              ref={previewAudioRef}
              src={selectedTrack.audio_url}
              controls
              onTimeUpdate={(e) => setPreviewTimeSec(e.currentTarget.currentTime)}
              className="w-full h-9"
            />
          </div>
        )}

        {/* Interactive Visual Waveform + Beat Markers + Draggable Lyrics Track */}
        <div
          ref={timelineBarRef}
          className="p-3 rounded bg-background border border-border flex flex-col gap-3 select-none"
        >
          {timeline.waveform_peaks.length === 0 ? (
            <div className="h-24 flex items-center justify-center font-body text-body-xs text-on-surface-muted">
              Chưa có sóng âm. Nhập tệp MP3/WAV hoặc ghi âm ở bước 2 để chạy phân tích Librosa DSP cục bộ.
            </div>
          ) : (
            <>
              <div className="relative h-24 w-full">
                <svg width="100%" height="96" viewBox="0 0 1000 96" preserveAspectRatio="none">
                  {/* Active Audio Segments from Librosa */}
                  {(timeline.segments ?? []).map((seg, idx) =>
                    seg.label === 'ACTIVE' ? (
                      <rect
                        key={`seg-${idx}`}
                        x={(seg.start_sec / durationSec) * 1000}
                        y={0}
                        width={Math.max(2, ((seg.end_sec - seg.start_sec) / durationSec) * 1000)}
                        height={96}
                        fill="#47C992"
                        opacity={0.08}
                      />
                    ) : null,
                  )}
                  {/* RMS Waveform Bars */}
                  {timeline.waveform_peaks.map((amp, i) => {
                    const barW = 1000 / timeline.waveform_peaks.length;
                    const h = Math.max(4, amp * 82);
                    return (
                      <rect
                        key={i}
                        x={i * barW + 0.5}
                        y={48 - h / 2}
                        width={Math.max(2, barW - 1.5)}
                        height={h}
                        rx={1.5}
                        fill="#8B7CFF"
                        opacity={0.8}
                      />
                    );
                  })}
                  {/* Beat Markers */}
                  {timeline.beat_markers_sec.map((b, idx) => (
                    <line
                      key={`b-${idx}`}
                      x1={(b / durationSec) * 1000}
                      y1={0}
                      x2={(b / durationSec) * 1000}
                      y2={96}
                      stroke="#55B8C8"
                      strokeWidth={1.2}
                      opacity={0.55}
                    />
                  ))}
                  {/* Playhead */}
                  <line
                    x1={(previewTimeSec / durationSec) * 1000}
                    y1={0}
                    x2={(previewTimeSec / durationSec) * 1000}
                    y2={96}
                    stroke="#F59E0B"
                    strokeWidth={2.5}
                  />
                </svg>
              </div>

              {/* Draggable Lyrics Track Bars */}
              {timings.length > 0 && (
                <div className="relative h-14 w-full rounded bg-elevated/60 border border-border overflow-hidden">
                  {timings.map((item, idx) => {
                    const leftPct = Math.max(0, Math.min(99, (item.start_sec / durationSec) * 100));
                    const widthPct = Math.max(
                      2,
                      Math.min(100 - leftPct, ((item.end_sec - item.start_sec) / durationSec) * 100),
                    );
                    const isPlaying = previewTimeSec >= item.start_sec && previewTimeSec <= item.end_sec;
                    return (
                      <div
                        key={`bar-${item.line_id}-${idx}`}
                        style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                        onMouseDown={(e) => {
                          setDragging({
                            idx,
                            edge: 'move',
                            originX: e.clientX,
                            origStart: item.start_sec,
                            origEnd: item.end_sec,
                          });
                        }}
                        onClick={() => seekPreviewTo(item.start_sec)}
                        title={`${item.section_label}: ${item.text} (${item.start_sec}s - ${item.end_sec}s)`}
                        className={`absolute top-1.5 bottom-1.5 rounded border px-1.5 flex items-center cursor-grab overflow-hidden ${
                          isPlaying
                            ? 'bg-secondary/30 border-secondary text-on-surface'
                            : 'bg-primary/25 border-primary/60 text-on-surface'
                        }`}
                      >
                        {/* Left Resize Handle */}
                        <div
                          onMouseDown={(e) => {
                            e.stopPropagation();
                            setDragging({
                              idx,
                              edge: 'start',
                              originX: e.clientX,
                              origStart: item.start_sec,
                              origEnd: item.end_sec,
                            });
                          }}
                          className="absolute left-0 top-0 bottom-0 w-2 cursor-ew-resize bg-secondary/70 hover:bg-secondary"
                        />
                        <span className="truncate font-body text-[11px] pl-1.5 pr-1.5">
                          {item.section_label ? `[${item.section_label}] ` : ''}
                          {item.text}
                        </span>
                        {/* Right Resize Handle */}
                        <div
                          onMouseDown={(e) => {
                            e.stopPropagation();
                            setDragging({
                              idx,
                              edge: 'end',
                              originX: e.clientX,
                              origStart: item.start_sec,
                              origEnd: item.end_sec,
                            });
                          }}
                          className="absolute right-0 top-0 bottom-0 w-2 cursor-ew-resize bg-secondary/70 hover:bg-secondary"
                        />
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </div>

        {/* Numeric Fine-Tuning Table */}
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <span className="font-label text-label-sm text-on-surface">
              Chỉnh chi tiết mốc thời gian từng câu ({timings.length} câu)
            </span>
            <button
              type="button"
              onClick={() => {
                const lastEnd = timings.length > 0 ? timings[timings.length - 1].end_sec : 0;
                setTimings((prev) => [
                  ...prev,
                  {
                    line_id: `line-${prev.length + 1}`,
                    section_label: 'Chorus',
                    text: 'Câu hát mới...',
                    start_sec: Number((lastEnd + 0.2).toFixed(2)),
                    end_sec: Number((lastEnd + 3.2).toFixed(2)),
                    words: [],
                  },
                ]);
              }}
              className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-primary font-label text-label-xs text-on-surface"
            >
              + Thêm câu timing
            </button>
          </div>

          {timings.length > 0 && (
            <div className="flex flex-col gap-2 max-h-64 overflow-y-auto pr-1">
              {timings.map((item, idx) => (
                <div
                  key={`${item.line_id}-${idx}`}
                  className="grid grid-cols-12 gap-2 items-center p-2 rounded bg-background border border-border"
                >
                  <input
                    type="text"
                    value={item.section_label}
                    onChange={(e) =>
                      setTimings((prev) =>
                        prev.map((x, i) => (i === idx ? { ...x, section_label: e.target.value } : x)),
                      )
                    }
                    className="col-span-2 h-8 px-2 rounded bg-elevated border border-border font-mono text-mono-xs text-secondary"
                  />
                  <input
                    type="number"
                    step={0.1}
                    min={0}
                    value={item.start_sec}
                    onChange={(e) =>
                      setTimings((prev) =>
                        prev.map((x, i) => (i === idx ? { ...x, start_sec: Number(e.target.value) || 0 } : x)),
                      )
                    }
                    className="col-span-2 h-8 px-2 rounded bg-elevated border border-border font-mono text-mono-xs text-on-surface"
                  />
                  <input
                    type="number"
                    step={0.1}
                    min={0}
                    value={item.end_sec}
                    onChange={(e) =>
                      setTimings((prev) =>
                        prev.map((x, i) => (i === idx ? { ...x, end_sec: Number(e.target.value) || 0 } : x)),
                      )
                    }
                    className="col-span-2 h-8 px-2 rounded bg-elevated border border-border font-mono text-mono-xs text-on-surface"
                  />
                  <input
                    type="text"
                    value={item.text}
                    onChange={(e) =>
                      setTimings((prev) =>
                        prev.map((x, i) => (i === idx ? { ...x, text: e.target.value } : x)),
                      )
                    }
                    className="col-span-4 h-8 px-2.5 rounded bg-elevated border border-border font-body text-body-xs text-on-surface"
                  />
                  <button
                    type="button"
                    onClick={() => seekPreviewTo(item.start_sec)}
                    className="col-span-1 text-secondary hover:opacity-80 text-center"
                    title="Nghe thử từ mốc này"
                  >
                    <Icon name="play_arrow" className="text-[18px]" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setTimings((prev) => prev.filter((_, i) => i !== idx))}
                    className="col-span-1 text-on-surface-muted hover:text-error text-center"
                    title="Xóa câu"
                  >
                    <Icon name="delete" className="text-[16px]" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Hybrid Segments */}
        {workspace.audio_mode === 'HYBRID' && (
          <div className="pt-3 border-t border-border flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <span className="font-label text-label-sm text-secondary">
                Phân đoạn chuyển đổi chế độ âm thanh (Hybrid Mode)
              </span>
              <button
                type="button"
                onClick={() =>
                  setHybridSegments((prev) => [
                    ...prev,
                    {
                      segment_id: `seg-${prev.length + 1}`,
                      start_sec: prev.length > 0 ? prev[prev.length - 1].end_sec : 0,
                      end_sec: (prev.length > 0 ? prev[prev.length - 1].end_sec : 0) + 10,
                      mode: prev.length % 2 === 0 ? 'NARRATION' : 'SINGING',
                      note: '',
                    },
                  ])
                }
                className="px-2.5 py-1 rounded bg-elevated border border-border hover:border-secondary font-label text-label-xs text-on-surface"
              >
                + Thêm đoạn Hybrid
              </button>
            </div>
            {hybridSegments.map((seg, idx) => (
              <div key={`${seg.segment_id}-${idx}`} className="grid grid-cols-12 gap-2 items-center p-2 rounded bg-background border border-border">
                <select
                  value={seg.mode}
                  onChange={(e) =>
                    setHybridSegments((prev) =>
                      prev.map((s, i) => (i === idx ? { ...s, mode: e.target.value as HybridSegmentItem['mode'] } : s)),
                    )
                  }
                  className="col-span-3 h-8 px-2 rounded bg-elevated border border-border font-body text-body-xs text-on-surface"
                >
                  <option value="SINGING">Giọng hát (Singing)</option>
                  <option value="NARRATION">Thuyết minh (Narration)</option>
                  <option value="DIALOGUE">Hội thoại (Dialogue)</option>
                  <option value="INSTRUMENTAL">Nhạc không lời</option>
                </select>
                <input
                  type="number"
                  step={0.5}
                  value={seg.start_sec}
                  onChange={(e) =>
                    setHybridSegments((prev) =>
                      prev.map((s, i) => (i === idx ? { ...s, start_sec: Number(e.target.value) || 0 } : s)),
                    )
                  }
                  className="col-span-2 h-8 px-2 rounded bg-elevated border border-border font-mono text-mono-xs text-on-surface"
                />
                <input
                  type="number"
                  step={0.5}
                  value={seg.end_sec}
                  onChange={(e) =>
                    setHybridSegments((prev) =>
                      prev.map((s, i) => (i === idx ? { ...s, end_sec: Number(e.target.value) || 0 } : s)),
                    )
                  }
                  className="col-span-2 h-8 px-2 rounded bg-elevated border border-border font-mono text-mono-xs text-on-surface"
                />
                <input
                  type="text"
                  placeholder="Ghi chú chuyển cảnh âm thanh..."
                  value={seg.note}
                  onChange={(e) =>
                    setHybridSegments((prev) =>
                      prev.map((s, i) => (i === idx ? { ...s, note: e.target.value } : s)),
                    )
                  }
                  className="col-span-4 h-8 px-2 rounded bg-elevated border border-border font-body text-body-xs text-on-surface"
                />
                <button
                  type="button"
                  onClick={() => setHybridSegments((prev) => prev.filter((_, i) => i !== idx))}
                  className="col-span-1 text-on-surface-muted hover:text-error"
                >
                  <Icon name="delete" className="text-[16px]" />
                </button>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
