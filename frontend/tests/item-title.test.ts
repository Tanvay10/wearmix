import { describe, expect, it } from 'vitest';
import { itemTitle } from '@/lib/item-title';
import type { Item } from '@/lib/types';

function item(overrides: Partial<Item>): Item {
  return {
    id: 'item-1',
    user_id: 'user-1',
    type: 'unknown',
    favorite: false,
    image_path: '',
    image_review_required: false,
    tags: { colors: [], style: [], season: [] },
    colors: [],
    status: 'ready',
    ai_processed: true,
    tagging_status: 'tagged',
    wear_count: 0,
    suggestion_count: 0,
    acceptance_count: 0,
    wears_since_wash: 0,
    needs_wash: false,
    effective_wash_interval: 0,
    additional_images: [],
    is_archived: false,
    created_at: '',
    updated_at: '',
    ...overrides,
  };
}

const label = (value: string) => value.replace(/-/g, ' ').replace(/^./, (char) => char.toUpperCase());
const typeLabel = (value: string) => value.replace(/^./, (char) => char.toUpperCase());
const subtypeLabel = (value: string) => value.replace(/-/g, ' ').replace(/^./, (char) => char.toUpperCase());

describe('itemTitle', () => {
  it('uses saved color and subtype to make a specific shirt title', () => {
    expect(
      itemTitle(
        item({ type: 'shirt', subtype: 'button-down', primary_color: 'light-blue' }),
        typeLabel,
        subtypeLabel,
        label,
      ),
    ).toBe('Light blue button down shirt');
  });

  it('avoids repeating a category already represented by its subtype', () => {
    expect(
      itemTitle(
        item({ type: 'pants', subtype: 'trousers', primary_color: 'blue' }),
        typeLabel,
        subtypeLabel,
        label,
      ),
    ).toBe('Blue trousers');
    expect(
      itemTitle(
        item({ type: 'shoes', subtype: 'loafers', primary_color: 'brown' }),
        typeLabel,
        subtypeLabel,
        label,
      ),
    ).toBe('Brown loafers');
  });

  it('keeps a name the user entered', () => {
    expect(
      itemTitle(
        item({ type: 'shirt', name: 'My favorite shirt', primary_color: 'blue' }),
        typeLabel,
        subtypeLabel,
        label,
      ),
    ).toBe('My favorite shirt');
  });
});
