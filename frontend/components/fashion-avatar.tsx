/**
 * Static front-facing fashion avatar used as the neutral figure in outfit
 * previews. Garments are shown beside it (never pasted onto the body); the
 * AI-generated preview replaces this illustration only after the user
 * explicitly requests it.
 */
export function FashionAvatar({ gender, className }: { gender: 'male' | 'female'; className?: string }) {
  const female = gender === 'female';
  const skin = female ? '#E8B894' : '#DEA87E';
  const skinDark = female ? '#CD9A76' : '#C99B78';
  const hair = female ? '#3B2718' : '#33241B';
  const shirt = female ? '#B0A8C4' : '#B9BDC4';
  const pants = female ? '#767C8C' : '#68707F';

  return (
    <svg viewBox="0 0 200 420" role="img" aria-label={female ? 'Female avatar' : 'Male avatar'} className={className}>
      {female && <rect x="62" y="10" width="76" height="150" rx="32" fill={hair} />}
      {/* legs */}
      <path d={female ? 'M62 208 L96 208 L94 384 L64 384 Z' : 'M58 208 L96 208 L94 384 L60 384 Z'} fill={pants} />
      <path d={female ? 'M104 208 L138 208 L136 384 L106 384 Z' : 'M104 208 L142 208 L140 384 L106 384 Z'} fill={pants} />
      {/* shoes */}
      <rect x="56" y="382" width="46" height="15" rx="7" fill="#F4F4F1" stroke="#D9D9D4" />
      <rect x="102" y="382" width="46" height="15" rx="7" fill="#F4F4F1" stroke="#D9D9D4" />
      {/* torso (neutral tee) */}
      <path
        d={female ? 'M68 208 L66 96 Q66 82 82 80 L118 80 Q134 82 134 96 L132 208 Z' : 'M58 208 L58 94 Q58 80 74 78 L126 78 Q142 80 142 94 L142 208 Z'}
        fill={shirt}
      />
      {/* sleeves */}
      <path d={female ? 'M66 96 L46 124 L62 136 L70 108 Z' : 'M58 94 L34 120 L52 134 L64 104 Z'} fill={shirt} />
      <path d={female ? 'M134 96 L154 124 L138 136 L130 108 Z' : 'M142 94 L166 120 L148 134 L136 104 Z'} fill={shirt} />
      {/* forearms + hands */}
      <path d={female ? 'M48 128 L64 134 L60 224 L44 218 Z' : 'M38 126 L54 132 L50 224 L34 218 Z'} fill={skin} />
      <path d={female ? 'M152 128 L136 134 L140 224 L156 218 Z' : 'M162 126 L146 132 L150 224 L166 218 Z'} fill={skin} />
      <ellipse cx={female ? 52 : 42} cy="230" rx="9" ry="12" fill={skin} />
      <ellipse cx={female ? 148 : 158} cy="230" rx="9" ry="12" fill={skin} />
      {/* neck + head */}
      <rect x="92" y="58" width="16" height="20" fill={skinDark} />
      <ellipse cx="100" cy="40" rx="27" ry="30" fill={skin} />
      {female ? (
        <>
          <path d="M73 40a27 30 0 0 1 54 0l-4-14a27 22 0 0 0-46 0z" fill={hair} />
          <rect x="64" y="52" width="14" height="108" rx="7" fill={hair} />
          <rect x="122" y="52" width="14" height="108" rx="7" fill={hair} />
        </>
      ) : (
        <path d="M73 40a27 30 0 0 1 54 0l-3-12a27 24 0 0 0-48 0z" fill={hair} />
      )}
      {/* collar */}
      <path d="M88 79q12 10 24 0" stroke={skinDark} strokeWidth="4" fill="none" strokeLinecap="round" />
    </svg>
  );
}
