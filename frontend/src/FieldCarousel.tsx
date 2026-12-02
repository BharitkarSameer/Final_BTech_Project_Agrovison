import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

const SLIDES = [
  { src: "/images/irrigation.jpg", title: "slides.rowsTitle", caption: "slides.rowsCaption" },
  { src: "/images/hero.jpg", title: "slides.harvestTitle", caption: "slides.harvestCaption" },
  { src: "/images/tractor.jpg", title: "slides.opsTitle", caption: "slides.opsCaption" },
  { src: "/images/green-rows.jpg", title: "slides.adjacentTitle", caption: "slides.adjacentCaption" },
  { src: "/images/aerial-fields.jpg", title: "slides.maizeTitle", caption: "slides.maizeCaption" },
];

export default function FieldCarousel() {
  const { t } = useTranslation();
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || paused) return;
    const id = window.setInterval(() => {
      setIndex((n) => (n + 1) % SLIDES.length);
    }, 6500);
    return () => window.clearInterval(id);
  }, [paused]);

  function go(next: number) {
    setIndex((next + SLIDES.length) % SLIDES.length);
  }

  return (
    <section
      className="carousel"
      aria-roledescription="carousel"
      aria-label={t("slides.label")}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      <div className="carousel-viewport">
        {SLIDES.map((slide, i) => (
          <figure key={slide.src} className={i === index ? "carousel-slide is-active" : "carousel-slide"} aria-hidden={i !== index}>
            <img src={slide.src} alt={t(slide.title)} />
            <figcaption>
              <strong>{t(slide.title)}</strong>
              <span>{t(slide.caption)}</span>
            </figcaption>
          </figure>
        ))}
      </div>
      <button type="button" className="carousel-btn prev" aria-label={t("slides.prev")} onClick={() => go(index - 1)}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6" /></svg>
      </button>
      <button type="button" className="carousel-btn next" aria-label={t("slides.next")} onClick={() => go(index + 1)}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6" /></svg>
      </button>
      <div className="carousel-dots" role="tablist" aria-label="Slides">
        {SLIDES.map((slide, i) => (
          <button
            key={slide.src}
            type="button"
            role="tab"
            aria-selected={i === index}
            aria-label={t(slide.title)}
            className={i === index ? "on" : ""}
            onClick={() => go(i)}
          />
        ))}
      </div>
    </section>
  );
}
