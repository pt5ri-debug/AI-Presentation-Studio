import type { Slide, SlideElement, Theme } from "@aps/contracts";

export interface SlidePreviewProps {
  slide: Slide;
  theme?: Theme | null;
  assetUrls?: Record<string, string>;
  slideWidth: number;
  slideHeight: number;
}

function percent(value: number, total: number): string {
  return `${(value / total) * 100}%`;
}

function fontStyle(
  payload: Record<string, unknown>,
  slideWidth: number,
): { fontSize: string; fontWeight: number | undefined } {
  const points = typeof payload.font_size === "number" ? payload.font_size : 17;
  return {
    fontSize: `${((points / (slideWidth * 72)) * 100).toFixed(3)}cqw`,
    fontWeight: payload.bold ? 700 : undefined,
  };
}

export function SlidePreview({
  slide,
  theme,
  assetUrls = {},
  slideWidth,
  slideHeight,
}: SlidePreviewProps) {
  const tokens = theme?.tokens;
  const background =
    slide.layout === "title" || slide.layout === "section_divider"
      ? (tokens?.primary ?? "#1F6FEB")
      : (tokens?.background ?? "#FFFFFF");
  const elements = [...(slide.elements ?? [])].sort(
    (a, b) => (a.z_index ?? 0) - (b.z_index ?? 0),
  );

  return (
    <div
      className="slide-preview"
      style={{
        aspectRatio: `${slideWidth} / ${slideHeight}`,
        background,
        direction: slide.direction,
      }}
      data-testid="slide-preview"
    >
      {elements.map((element) => (
        <PreviewElement
          key={element.id}
          element={element}
          assetUrls={assetUrls}
          slideWidth={slideWidth}
          slideHeight={slideHeight}
          tokens={tokens}
        />
      ))}
    </div>
  );
}

function PreviewElement({
  element,
  assetUrls,
  slideWidth,
  slideHeight,
  tokens,
}: {
  element: SlideElement;
  assetUrls: Record<string, string>;
  slideWidth: number;
  slideHeight: number;
  tokens?: Theme["tokens"];
}) {
  const payload = element.payload ?? {};
  const style = {
    left: percent(element.x, slideWidth),
    top: percent(element.y, slideHeight),
    width: percent(element.w, slideWidth),
    height: percent(element.h, slideHeight),
    zIndex: element.z_index,
  };

  if (element.kind === "text" || element.kind === "footer") {
    const text = String(payload.text ?? "");
    const paragraphs = Array.isArray(payload.paragraphs)
      ? (payload.paragraphs as Array<{ text?: string } | string>)
      : [];
    const paragraphText = paragraphs.map((paragraph) =>
      typeof paragraph === "string" ? paragraph : (paragraph.text ?? ""),
    );
    const bullets = Array.isArray(payload.bullets)
      ? (payload.bullets as string[])
      : payload.bullets === true
        ? paragraphText
        : [];
    const align = (payload.align as string | undefined) ?? "left";
    return (
      <div
        className={`slide-preview-text slide-preview-role-${String(payload.role ?? element.kind)}`}
        style={{
          ...style,
          ...fontStyle(payload, slideWidth),
          color: String(payload.color ?? tokens?.text ?? "#131A2A"),
          textAlign: align as "left" | "center" | "right",
          direction: (payload.direction as "ltr" | "rtl" | undefined) ?? undefined,
          fontFamily: String(payload.font_family ?? tokens?.body_font ?? "Segoe UI"),
          whiteSpace: "pre-wrap",
        }}
      >
        {element.kind === "footer" ? (
          <span>{text || String(payload.number ?? "")}</span>
        ) : bullets.length ? (
          <ul>
            {bullets.map((bullet, index) => (
              <li key={`${element.id}-${index}`}>{bullet}</li>
            ))}
          </ul>
        ) : paragraphText.length ? (
          paragraphText.map((paragraph, index) => (
            <p key={`${element.id}-${index}`}>{paragraph}</p>
          ))
        ) : (
          text
        )}
      </div>
    );
  }

  if (element.kind === "image") {
    const assetId = String(payload.asset_id ?? "");
    const url = assetUrls[assetId];
    return (
      <div className="slide-preview-image" style={style}>
        {url ? (
          <img src={url} alt={String(payload.alt ?? "")} />
        ) : (
          <span>{String(payload.alt ?? payload.caption ?? "Image")}</span>
        )}
      </div>
    );
  }

  if (element.kind === "chart") {
    const chart = (payload.chart ?? {}) as {
      categories?: string[];
      series?: Array<{ name?: string; values?: number[] }>;
      title?: string;
    };
    const categories = chart.categories ?? [];
    const values = chart.series?.[0]?.values ?? [];
    const max = Math.max(1, ...values);
    return (
      <div className="slide-preview-chart" style={style}>
        {chart.title ? <strong>{chart.title}</strong> : null}
        <div className="slide-preview-bars">
          {categories.map((category, index) => (
            <div key={`${element.id}-${category}`} className="slide-preview-bar">
              <span
                style={{
                  height: `${((values[index] ?? 0) / max) * 100}%`,
                  background: (payload.colors as string[] | undefined)?.[index % 5] ?? "#1F6FEB",
                }}
              />
              <small>{category}</small>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (element.kind === "table") {
    const table = (payload.table ?? {}) as {
      columns?: string[];
      rows?: string[][];
    };
    return (
      <div className="slide-preview-table" style={style}>
        <table>
          <thead>
            <tr>
              {(table.columns ?? []).map((column) => (
                <th key={`${element.id}-${column}`}>{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(table.rows ?? []).map((row, rowIndex) => (
              <tr key={`${element.id}-row-${rowIndex}`}>
                {row.map((cell, cellIndex) => (
                  <td key={`${element.id}-cell-${rowIndex}-${cellIndex}`}>{cell}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  if (element.kind === "diagram") {
    const nodes = (payload.nodes ?? []) as Array<{
      id: string;
      label: string;
      x: number;
      y: number;
      w: number;
      h: number;
      font_size?: number;
    }>;
    const edges = (payload.edges ?? []) as Array<{
      x1: number;
      y1: number;
      x2: number;
      y2: number;
    }>;
    return (
      <div className="slide-preview-diagram" style={style}>
        <svg viewBox={`0 0 ${element.w} ${element.h}`} preserveAspectRatio="none">
          {edges.map((edge, index) => (
            <line
              key={`${element.id}-edge-${index}`}
              x1={edge.x1 - element.x}
              y1={edge.y1 - element.y}
              x2={edge.x2 - element.x}
              y2={edge.y2 - element.y}
              stroke={String(payload.text_color ?? tokens?.muted ?? "#4D5872")}
              strokeWidth={0.02}
              markerEnd="url(#arrow)"
            />
          ))}
          <defs>
            <marker id="arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto">
              <path d="M0,0 L6,3 L0,6 z" fill={String(payload.text_color ?? "#4D5872")} />
            </marker>
          </defs>
        </svg>
        {nodes.map((node) => (
          <div
            key={`${element.id}-${node.id}`}
            className="slide-preview-node"
            style={{
              left: percent(node.x - element.x, element.w),
              top: percent(node.y - element.y, element.h),
              width: percent(node.w, element.w),
              height: percent(node.h, element.h),
              background: String(payload.primary ?? tokens?.primary ?? "#1F6FEB"),
              color: String(payload.text_color ?? "#FFFFFF"),
              fontSize: `${(((node.font_size ?? 14) / (slideWidth * 72)) * 100).toFixed(3)}cqw`,
            }}
          >
            {node.label}
          </div>
        ))}
      </div>
    );
  }

  if (element.kind === "shape") {
    const text = String(payload.text ?? "");
    return (
      <div
        className="slide-preview-shape"
        style={{
          ...style,
          background: String(payload.fill ?? "transparent"),
          borderColor: String(payload.line ?? "transparent"),
          borderRadius: payload.shape === "round_rect" ? "8px" : 0,
          color: String(payload.text_color ?? tokens?.muted ?? "#4D5872"),
          ...fontStyle(payload, slideWidth),
        }}
      >
        {text}
      </div>
    );
  }

  return (
    <div className="slide-preview-placeholder" style={style}>
      {element.kind}
    </div>
  );
}
