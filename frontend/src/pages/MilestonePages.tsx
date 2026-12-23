import { Link } from 'react-router-dom';
import { Badge, EmptyState, Icon, Panel } from '../components/ui/Primitives';

interface MilestonePageConfig {
  title: string;
  subtitle: string;
  milestone: string;
  icon: string;
  highlights: string[];
  categoriesVN?: string[];
  notes?: string;
}

function MilestonePlaceholderView({ config }: { config: MilestonePageConfig }) {
  return (
    <div className="grid grid-cols-12 gap-gutter-xl items-start">
      <div className="col-span-12 xl:col-span-8 flex flex-col gap-gutter-xl">
        <section className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <div className="flex items-center gap-2.5">
              <h1 className="font-headline text-headline-lg text-on-surface">{config.title}</h1>
              <Badge tone="secondary">Chưa triển khai · {config.milestone}</Badge>
            </div>
            <p className="font-body text-body-md text-on-surface-muted">{config.subtitle}</p>
          </div>
        </section>

        {config.categoriesVN && (
          <Panel className="p-4 flex flex-col gap-2.5">
            <span className="font-label text-label-sm uppercase text-on-surface-muted">
              Danh mục chuẩn tiếng Việt (sẽ kích hoạt ở {config.milestone})
            </span>
            <div className="flex flex-wrap gap-2">
              {config.categoriesVN.map((cat) => (
                <Badge key={cat} tone="neutral">
                  {cat}
                </Badge>
              ))}
            </div>
          </Panel>
        )}

        <EmptyState
          icon={config.icon}
          milestoneBadge={`Lộ trình ${config.milestone} — Chưa triển khai`}
          title={`Phân hệ "${config.title}" chưa được kích hoạt`}
          description={
            config.notes ??
            `Phân hệ này thuộc phạm vi ${config.milestone} theo Kế hoạch triển khai. Hệ thống hiện đang hoàn tất M0 (Nền tảng & 16 màn hình) và M1 (Studio kiến thức với Gemini API thật). Không sử dụng dữ liệu giả hoặc nút giả.`
          }
          action={
            <Link
              to="/knowledge-studio"
              className="inline-flex items-center gap-2 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-lg hover:opacity-90"
            >
              <Icon name="menu_book" className="text-[18px]" />
              <span>Quay lại Studio kiến thức (M1)</span>
            </Link>
          }
        />
      </div>

      <aside className="col-span-12 xl:col-span-4 flex flex-col gap-gutter-xl">
        <Panel className="p-gutter-xl flex flex-col gap-3">
          <h2 className="font-headline text-title-lg text-on-panel">
            Phạm vi dự kiến ({config.milestone})
          </h2>
          <ul className="flex flex-col gap-2 font-body text-body-sm text-on-surface-muted">
            {config.highlights.map((item) => (
              <li key={item} className="flex items-start gap-2">
                <Icon name="radio_button_unchecked" className="text-secondary text-[14px] mt-1 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </Panel>
      </aside>
    </div>
  );
}

export function AiFilmStudioPage() {
  return (
    <MilestonePlaceholderView
      config={{
        title: 'Studio phim AI',
        subtitle: 'Xây dựng Story Bible, Character Bible, Location Bible và kịch bản điện ảnh nhiều phân cảnh.',
        milestone: 'M8',
        icon: 'theaters',
        highlights: [
          'Quản lý Story Bible, Character Bible, Location Bible và Visual Bible gắn với dự án.',
          'Biên kịch đa phân cảnh kèm chỉ dẫn góc máy, lời thoại và cảnh báo tính nhất quán (continuity).',
          'Duyệt từng giai đoạn trước khi chuyển sang tạo ảnh tham chiếu và nhiều bản quay (take).',
        ],
      }}
    />
  );
}

export function VideoLibraryPage() {
  return (
    <MilestonePlaceholderView
      config={{
        title: 'Thư viện video',
        subtitle: 'Xem trước, kiểm tra thông số kỹ thuật và xuất các video đã dựng hoàn chỉnh bằng FFmpeg cục bộ.',
        milestone: 'M7',
        icon: 'video_library',
        highlights: [
          'Quản lý đầu ra MP4 đã render kèm giọng đọc tiếng Việt (TTS), nhạc/SFX và phụ đề SRT/ASS.',
          'Báo cáo trung thực độ phân giải gốc AI và độ phân giải xuất FFmpeg (ghi rõ nếu có upscale).',
          'Lưu siêu dữ liệu kỹ thuật và mở tệp trực tiếp từ thư mục storage cục bộ.',
        ],
      }}
    />
  );
}
