/** One set of line icons, drawn on a 24 grid with the same stroke. */
const PATHS = {
  farm: "M3 20h18M5 20v-7l7-6 7 6v7M9 20v-4h6v4M12 7V3l4 1.5L12 6",
  district: "M9 4 3 6.5v13L9 17l6 3 6-2.5v-13L15 7 9 4zM9 4v13M15 7v13",
  leaf: "M5 19C5 9 11 4 20 4c0 9-5 15-13 15-1 0-2 0-2 0zM5 19c2-5 5-8 9-10",
  schemes: "M5 3h10l4 4v14H5V3zM15 3v4h4M8.5 12h7M8.5 16h7",
  data: "M4 20h16M7 20v-6M12 20V9M17 20V5",
  mic: "M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM6 11a6 6 0 0 0 12 0M12 17v4",
  send: "M4 12 20 4l-5 16-3.5-6.5L4 12z",
  close: "M6 6l12 12M18 6 6 18",
  sound: "M4 9.5v5h3.5L12 18V6L7.5 9.5H4zM15.5 9a4 4 0 0 1 0 6M18 6.5a8 8 0 0 1 0 11",
  stop: "M7 7h10v10H7z",
  arrow: "M5 12h14M13 6l6 6-6 6",
  satellite: "M8 12l4 4M4 8l4-4 4 4-4 4-4-4zM12 16l4-4 4 4-4 4-4-4zM10 10l4 4M5 15a4 4 0 0 0 4 4",
  rain: "M7 15a4 4 0 0 1 0-8 5 5 0 0 1 9.6 1A3.5 3.5 0 0 1 17 15H7zM9 18l-1 3M13 18l-1 3M17 18l-1 3",
  chat: "M4 5h16v11H10l-5 4v-4H4V5zM8 9.5h8M8 12.5h5",
} as const;
export type IconName = keyof typeof PATHS;

export default function Icon({ name, size = 22 }: { name: IconName; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
