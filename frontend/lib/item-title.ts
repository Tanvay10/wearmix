import type { Item } from '@/lib/types';

type Label = (value: string) => string;

function lowerFirst(value: string): string {
  return value ? value.charAt(0).toLocaleLowerCase() + value.slice(1) : value;
}

const STANDALONE_SUBTYPES: Record<string, string[]> = {
  pants: ['trousers', 'jeans', 'shorts'],
  shoes: ['loafers', 'sneakers', 'boots', 'sandals', 'heels', 'flats'],
};

/** Builds a useful fallback title from saved AI metadata without overwriting a custom name. */
export function itemTitle(
  item: Item,
  typeLabel: Label,
  subtypeLabel: Label,
  colorLabel: Label,
  fallbackLabel?: string,
): string {
  const customName = item.name?.trim();
  if (customName && customName.toLowerCase() !== 'unknown') return customName;

  const subtype = item.subtype?.trim();
  const subtypeKey = subtype?.toLowerCase().replace(/\s+/g, '-');
  const typeKey = item.type.toLowerCase();
  const specificName = subtype
    ? typeKey === 'unknown' || STANDALONE_SUBTYPES[typeKey]?.includes(subtypeKey ?? '')
      ? lowerFirst(subtypeLabel(subtype))
      : `${lowerFirst(subtypeLabel(subtype))} ${lowerFirst(typeLabel(item.type))}`
    : typeKey === 'unknown'
      ? ''
      : typeLabel(item.type);

  const rawColor = item.primary_color || item.tags?.primary_color || item.colors?.[0] || item.tags?.colors?.[0];
  const color = rawColor ? colorLabel(rawColor) : '';
  const title = [color, color ? lowerFirst(specificName) : specificName]
    .filter(Boolean)
    .join(' ')
    .replace(/\s+/g, ' ')
    .trim();
  return title ? title.charAt(0).toLocaleUpperCase() + title.slice(1) : (fallbackLabel ?? typeLabel(item.type));
}
