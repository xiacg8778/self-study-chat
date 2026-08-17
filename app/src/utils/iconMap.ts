import {
  Bot,
  Code,
  Globe,
  Sparkles,
  FileText,
  Lightbulb,
  GraduationCap,
  BookOpen
} from 'lucide-react';
import type { LucideProps } from 'lucide-react';
import type { ForwardRefExoticComponent, RefAttributes, SVGProps, SVGAttributes } from 'react';

/** 兼容 lucide-react 图标组件的最小 props 类型（size 支持 number/string） */
export type IconComponent = ForwardRefExoticComponent<
  Omit<SVGProps<SVGSVGElement>, 'ref'> & SVGAttributes<SVGSVGElement> & { size?: string | number } & RefAttributes<SVGSVGElement>
>;

// Icon 映射
export const ICON_MAP: Record<string, IconComponent> = {
  Bot,
  Sparkles,
  Code,
  FileText,
  Globe,
  Lightbulb,
  GraduationCap,
  BookOpen,
};

export type { LucideProps };
