// One icon component over one icon set (spec 01 FND-25). The set is lucide, bundled with the app,
// so nothing is fetched. Add a name here, and a catalogue entry, before using a new icon.
import {
  Check,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  CircleCheck,
  CircleHelp,
  Download,
  EllipsisVertical,
  Files,
  House,
  Info,
  LayoutDashboard,
  LayoutGrid,
  List,
  Lock,
  MessageSquare,
  Network,
  PanelLeftClose,
  PanelLeftOpen,
  Pencil,
  PencilRuler,
  Plus,
  RotateCcw,
  Scale,
  Search,
  Sparkles,
  Trash2,
  TriangleAlert,
  Truck,
  User,
  X,
  type LucideIcon,
} from "lucide-react";
import { cx } from "../cx";
import styles from "./Icon.module.css";

const ICONS = {
  home: House,
  overview: LayoutDashboard,
  frame: Network,
  discover: Search,
  design: PencilRuler,
  decide: Scale,
  deliver: Truck,
  deliverables: Files,
  "chevron-down": ChevronDown,
  "chevron-right": ChevronRight,
  collapse: PanelLeftClose,
  expand: PanelLeftOpen,
  plus: Plus,
  close: X,
  check: Check,
  warning: TriangleAlert,
  info: Info,
  error: CircleAlert,
  success: CircleCheck,
  kebab: EllipsisVertical,
  user: User,
  help: CircleHelp,
  refine: Sparkles,
  download: Download,
  edit: Pencil,
  delete: Trash2,
  grid: LayoutGrid,
  list: List,
  lock: Lock,
  comment: MessageSquare,
  reset: RotateCcw,
} as const satisfies Record<string, LucideIcon>;

export type IconName = keyof typeof ICONS;
export const ICON_NAMES = Object.keys(ICONS) as IconName[];

interface IconProps {
  name: IconName;
  /** Give a label only when the icon stands alone. Beside text it is decorative. */
  label?: string;
  size?: "md" | "lg";
}

export function Icon({ name, label, size = "md" }: IconProps) {
  const Glyph = ICONS[name];
  return (
    <Glyph
      className={cx(styles.icon, styles[size])}
      aria-hidden={label ? undefined : true}
      role={label ? "img" : undefined}
      aria-label={label}
      focusable="false"
    />
  );
}
