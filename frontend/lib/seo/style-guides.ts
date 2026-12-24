/**
 * Editorial style guides published under /style-guides.
 * Each guide answers one real styling question, links to the matching
 * WearMix feature page, and sits in the sitemap for SEO.
 */

export interface GuideSection {
  heading: string;
  paragraphs: string[];
  bullets?: string[];
}

export interface StyleGuide {
  slug: string;
  /** H1 and card title. */
  title: string;
  metaTitle: string;
  metaDescription: string;
  keywords: string[];
  summary: string;
  image: string;
  imageAlt: string;
  intro: string[];
  sections: GuideSection[];
  faqs: { question: string; answer: string }[];
  /** Slug in lib/seo/feature-pages that this guide supports. */
  relatedFeatureSlug: string;
}

export const STYLE_GUIDES: StyleGuide[] = [
  {
    slug: 'how-to-build-a-digital-wardrobe',
    title: 'How to Build a Digital Wardrobe',
    metaTitle: 'How to Build a Digital Wardrobe — Step-by-Step Guide | WearMix',
    metaDescription:
      'Build a digital wardrobe in an afternoon: photograph your clothes, sort by category and colour, and start generating outfit combinations from what you own.',
    keywords: ['how to build a digital wardrobe', 'digital wardrobe guide', 'virtual closet setup'],
    summary: 'Photograph, sort, combine: the complete setup for a searchable digital closet.',
    image: '/wearmix-fashion-images/web/digital-wardrobe-grid.jpg',
    imageAlt: 'Organized wardrobe flat lay with folded shirts, sweaters, jackets, trousers, shoes and handbags arranged by category',
    intro: [
      'A digital wardrobe is only useful if it reflects your real closet. The good news: building one takes a single photo session, not a weekend of data entry.',
      'This guide walks through the setup WearMix is designed around — photograph each piece, let automatic tags do the sorting, then start pairing.',
    ],
    sections: [
      {
        heading: 'Start with what you actually wear',
        paragraphs: [
          'Begin with the pieces you reach for weekly: favourite shirts, knits, jeans, trousers, shoes. Add occasion wear later. A lean, honest digital wardrobe beats a complete but stale one.',
        ],
        bullets: [
          'Work category by category so nothing is skipped',
          'Use plain backgrounds and daylight for clean photos',
          'Keep tags simple — category and colour carry most of the value',
        ],
      },
      {
        heading: 'Let photos become categories and colours',
        paragraphs: [
          'In WearMix, AI reads each garment photo and suggests its category, colour, fabric and season. You confirm or adjust, and your closet becomes searchable by any of those attributes.',
          'Colour grouping is where the magic happens: seeing all your navy, cream and olive pieces together immediately suggests combinations you had not tried.',
        ],
      },
      {
        heading: 'Combine, save, repeat',
        paragraphs: [
          'Once pieces are in, build combinations by occasion and save the ones you like. Your saved outfits become next week’s rotation, and your outfit history shows what you genuinely wear.',
        ],
      },
    ],
    faqs: [
      {
        question: 'How long does it take to digitize a wardrobe?',
        answer: 'Most people finish the pieces they wear weekly in one photo session. Start with favourites and basics; you can add the rest any time.',
      },
      {
        question: 'Do I need to type tags for every item?',
        answer: 'No. WearMix suggests category, colour, fabric and season from each photo. You can adjust anything, but typing is optional.',
      },
    ],
    relatedFeatureSlug: 'digital-wardrobe',
  },
  {
    slug: 'how-to-organize-your-wardrobe',
    title: 'How to Organize Your Wardrobe (Digitally and Physically)',
    metaTitle: 'How to Organize Your Wardrobe — Room + Digital Closet Guide | WearMix',
    metaDescription:
      'Organize your wardrobe once, digitally and physically: group by category and colour, surface forgotten pieces, and keep the system maintained with WearMix.',
    keywords: ['how to organize your wardrobe', 'closet organization tips', 'organize clothes'],
    summary: 'Category groups, colour stories and a digital twin that keeps everything findable.',
    image: '/features/web/digital-wardrobe.jpg',
    imageAlt: 'A minimalist wardrobe rail with shirts, knitwear, blazers and dresses organized on hangers, shoes below',
    intro: [
      'A tidy rail you cannot search is only half organized. The durable system pairs a physical arrangement you can see with a digital wardrobe you can query.',
      'Sort physically by category, then mirror the same structure digitally in WearMix — the two reinforce each other every time you get dressed.',
    ],
    sections: [
      {
        heading: 'Group by category first, colour second',
        paragraphs: [
          'Shirts together, knitwear together, trousers together. Within each group, order by colour from light to dark. You will spot duplicates instantly — the fifth white shirt rarely survives this audit.',
        ],
        bullets: [
          'Everyday rail: the pieces you rotate weekly',
          'Occasion zone: festive and formal pieces, still digitized',
          'Donate-or-diagnose pile: anything untouched for a year',
        ],
      },
      {
        heading: 'Mirror the system in your digital wardrobe',
        paragraphs: [
          'Photograph each group into WearMix. Because AI tags category and colour, your digital closet inherits the same order — and becomes searchable when you are packing, shopping or planning.',
        ],
      },
      {
        heading: 'Maintain it in five minutes a month',
        paragraphs: [
          'New purchases get photographed the day they come home. Once a month, check your WearMix analytics: most-worn pieces, forgotten favourites and duplicates tell you exactly what to adjust.',
        ],
      },
    ],
    faqs: [
      {
        question: 'What is the best way to organize a wardrobe?',
        answer: 'By category first and colour second, with everyday pieces most accessible. Mirroring the same groups in a digital wardrobe like WearMix makes the system searchable anywhere.',
      },
      {
        question: 'How often should I reorganize?',
        answer: 'A full reset once or twice a year, plus a five-minute monthly check of what you are actually wearing.',
      },
    ],
    relatedFeatureSlug: 'digital-wardrobe',
  },
  {
    slug: 'create-more-outfits-from-clothes-you-own',
    title: 'How to Create More Outfits From Clothes You Own',
    metaTitle: 'How to Create More Outfits From Clothes You Already Own | WearMix',
    metaDescription:
      'More outfits, same wardrobe: use colour stories, layering formulas and outfit previews in WearMix to build new combinations from clothes you already own.',
    keywords: ['create more outfits from clothes you own', 'more outfit combinations', 'wear clothes you own'],
    summary: 'Colour stories, layering and one-change swaps that multiply a fixed wardrobe.',
    image: '/features/web/ai-outfit-suggestions.jpg',
    imageAlt: 'Neutral outfit flat lay with a cream knit sweater, beige trousers, white sneakers and a brown handbag',
    intro: [
      'Most closets already contain more outfits than their owner uses. The gap is combination, not quantity: pieces are worn with the same partners forever because those pairings are habitual, not optimal.',
      'Three techniques close the gap — colour stories, layering formulas, and one-change swaps — and WearMix lets you preview all three before you get dressed.',
    ],
    sections: [
      {
        heading: 'Build colour stories, not outfits',
        paragraphs: [
          'Pick a palette of three or four colours that all work together — cream, beige, denim blue and brown, for example. Every piece in that palette combines with every other, so outfit count multiplies without new purchases.',
        ],
        bullets: [
          'Count a piece by how many partners it has, not by compliments',
          'Neutrals are multipliers: they pair with everything',
          'One accent colour per palette keeps combinations coherent',
        ],
      },
      {
        heading: 'Use layering formulas',
        paragraphs: [
          'Base + layer + finish is a formula, not a purchase. Tee + open shirt, knit + blazer, dress + denim jacket: each formula turns single pieces into multiple outfits across seasons.',
        ],
      },
      {
        heading: 'Make one-change swaps',
        paragraphs: [
          'Take an outfit you love and change exactly one element — shoes, bag, or layer. Previewing the swap in WearMix shows whether the new combination still works, which is how wardrobes quietly double.',
        ],
      },
    ],
    faqs: [
      {
        question: 'How many outfits can a capsule wardrobe make?',
        answer: 'With a coherent palette of 20–30 pieces, combinations run into the hundreds — the limiting factor is usually creativity, which previews and saved outfits directly address.',
      },
      {
        question: 'How does WearMix help me find new combinations?',
        answer: 'WearMix suggests pairings from your digitized wardrobe by occasion and lets you preview full combinations, swap pieces and save the results.',
      },
    ],
    relatedFeatureSlug: 'ai-outfit-suggestions',
  },
  {
    slug: 'how-to-build-a-capsule-wardrobe',
    title: 'How to Build a Capsule Wardrobe',
    metaTitle: 'How to Build a Capsule Wardrobe That Actually Works | WearMix',
    metaDescription:
      'Build a capsule wardrobe from clothes you own: choose a palette, audit for duplicates, fill true gaps, and verify every piece combines in WearMix.',
    keywords: ['how to build a capsule wardrobe', 'capsule wardrobe guide', 'capsule wardrobe basics'],
    summary: 'Palette first, duplicates out, gaps filled only where combinations demand it.',
    image: '/features/web/virtual-try-on.jpg',
    imageAlt: 'Capsule wardrobe essentials on a white background: cream knit, white shirt, denim jacket, beige trousers, sneakers, handbag and watch',
    intro: [
      'A capsule wardrobe is not a shopping list — it is a small set of pieces that all combine with each other. Most people already own 80% of theirs; the work is selection, not acquisition.',
      'Digitize everything first. The audit that follows gets honest very quickly.',
    ],
    sections: [
      {
        heading: 'Choose the palette before the pieces',
        paragraphs: [
          'Pick two neutrals, one mid-tone and one accent that suit your skin tone and lifestyle. A capsule in cream, beige, denim and brown behaves completely differently from one in black, white and grey — choose deliberately.',
        ],
      },
      {
        heading: 'Audit ruthlessly',
        paragraphs: [
          'Photograph every candidate piece into WearMix, then check combination counts: a capsule piece should pair with at least three others. Duplicates and orphans — pieces that match nothing — leave the capsule.',
        ],
        bullets: [
          'Keep: worn weekly and pairs with 3+ pieces',
          'Maybe: loved but orphaned — does one addition rescue it?',
          'Cut: duplicates, poor fits, and pieces you only wear once a year',
        ],
      },
      {
        heading: 'Fill gaps last',
        paragraphs: [
          'Only after the audit, buy the missing multipliers: usually a versatile layer, one shoe style that works with everything, and a bag that closes the palette. Verify each purchase against your digital wardrobe before keeping it.',
        ],
      },
    ],
    faqs: [
      {
        question: 'How many pieces are in a capsule wardrobe?',
        answer: 'A common range is 25–40 pieces per season, but the right number is whatever your lifestyle repeats. The test is combination count, not the count itself.',
      },
      {
        question: 'Can I build a capsule from clothes I already own?',
        answer: 'Usually yes — most capsules are audits of existing wardrobes plus one or two connector pieces, not full replacements.',
      },
    ],
    relatedFeatureSlug: 'outfit-planner',
  },
  {
    slug: 'what-to-wear-on-a-first-date',
    title: 'What to Wear on a First Date',
    metaTitle: 'What to Wear on a First Date — Outfit Ideas for Him & Her | WearMix',
    metaDescription:
      'First date outfit ideas that work: a shirt-and-trousers formula for men, comfortable polished looks for women, and how to preview the combination in WearMix.',
    keywords: ['what to wear on a first date', 'first date outfit ideas', 'shirts for date'],
    summary: 'Comfortable, venue-matched and already in your closet: first-date formulas that work.',
    image: '/wearmix-fashion-images/web/date-night-outfit.jpg',
    imageAlt: 'Date night outfit flat lay with a black satin blouse, tailored trousers, pointed heels, a handbag and gold jewellery',
    intro: [
      'First-date dressing has one goal: look like the best-normal version of yourself, comfortably. The outfit should never be the most memorable thing about the evening.',
      'Both formulas below are built from ordinary pieces — the difference is combination and finish, which is exactly what WearMix previews.',
    ],
    sections: [
      {
        heading: 'For men: the shirt formula',
        paragraphs: [
          'A clean, well-fitted button-down with tailored trousers or dark jeans, minimal shoes and a watch. Choose the shirt colour to match the venue: white or light blue for dinner, a knit or short-sleeve shirt for coffee.',
        ],
        bullets: [
          'Avoid loud prints, gym wear and brand-heavy logos',
          'Shoes clean and scuff-free — they finish the read',
          'One layer (blazer or overshirt) adds polish without trying too hard',
        ],
      },
      {
        heading: 'For women: comfortable and polished',
        paragraphs: [
          'A dress you have worn before and love, or polished separates with shoes you can walk in. Familiar pieces beat new purchases: confidence is the styling element you cannot buy the same day.',
        ],
      },
      {
        heading: 'Preview it the night before',
        paragraphs: [
          'Combine the full look in WearMix — top, bottom, shoes, bag — and check it against the plan: walking distance, weather, restaurant formality. A saved backup look removes last-minute panic entirely.',
        ],
      },
    ],
    faqs: [
      {
        question: 'Is a shirt and trousers too formal for a first date?',
        answer: 'For dinner or drinks, it is a reliable sweet spot. For a coffee walk, swap trousers for dark jeans and the shirt for a knit — same formula, dialled down.',
      },
      {
        question: 'Should I buy something new for a first date?',
        answer: 'Generally no. An outfit you already know you look good in outperforms a rushed new purchase, and WearMix can preview combinations from your current wardrobe.',
      },
    ],
    relatedFeatureSlug: 'date-outfit-ideas',
  },
  {
    slug: 'how-to-plan-weekly-outfits',
    title: 'How to Plan Your Weekly Outfits',
    metaTitle: 'How to Plan Weekly Outfits in 15 Minutes | WearMix',
    metaDescription:
      'Plan a week of outfits in 15 minutes: anchor days on trusted pieces, rotate deliberately with outfit history, and preview the week in WearMix.',
    keywords: ['how to plan weekly outfits', 'weekly outfit planning', 'plan outfits for the week'],
    summary: 'Fifteen calm minutes on Sunday beats five panicked ones every morning.',
    image: '/features/web/outfit-planner.jpg',
    imageAlt: 'Four planned outfits laid out in panels: a casual hoodie look, an office blazer look, a lilac evening dress and a relaxed shirt outfit',
    intro: [
      'Outfit planning is not about rigid schedules — it is about moving the decisions to a calm moment and letting mornings run on rails.',
      'The method below takes about fifteen minutes and works with any wardrobe, especially one digitized in WearMix.',
    ],
    sections: [
      {
        heading: 'Anchor each day on one trusted piece',
        paragraphs: [
          'Start from the fixed points: Monday’s blazer, Wednesday’s favourite knit, Friday’s dress. Build around anchors rather than inventing from zero, and keep two wildcard days flexible.',
        ],
      },
      {
        heading: 'Rotate deliberately',
        paragraphs: [
          'Check your outfit history before planning: repeats of winning combinations are a feature. Deliberate rotation feels fresh even when the pieces are familiar, because the combinations differ.',
        ],
        bullets: [
          'Never repeat the exact combination two days running',
          'Spread statement pieces across the week',
          'Schedule the outfit you least want to wear early',
        ],
      },
      {
        heading: 'Preview the week, then let it go',
        paragraphs: [
          'Save the seven looks in WearMix. Weather and mood will change individual days — that is fine. Planning is a default, not a contract.',
        ],
      },
    ],
    faqs: [
      {
        question: 'How long does weekly outfit planning take?',
        answer: 'About fifteen minutes once your wardrobe is digitized, because combinations and favourites are already visible.',
      },
      {
        question: 'What if my plans change mid-week?',
        answer: 'Swap in a saved wildcard look. The point of planning is defaults you can break cheaply, not rules.',
      },
    ],
    relatedFeatureSlug: 'outfit-planner',
  },
  {
    slug: 'how-to-match-shirt-and-trouser-colours',
    title: 'How to Match Shirt and Trouser Colours',
    metaTitle: 'How to Match Shirt and Trouser Colours — Simple Combinations | WearMix',
    metaDescription:
      'Shirt and trouser colour combinations that always work for men and women, plus how to preview your exact pieces together in WearMix.',
    keywords: ['how to match shirt and trouser colours', 'shirt trouser colour combination', 'what colour trousers with a white shirt'],
    summary: 'The reliable pairings, the risky ones, and how to preview your own before wearing.',
    image: '/features/web/mens-outfit-ideas.jpg',
    imageAlt: 'Men’s outfit flat lay with a camel blazer, white shirt, dark trousers, loafers, belt and watch',
    intro: [
      'Shirt-and-trouser is the most common outfit structure there is — and the most commonly mismatched. Colour is the whole game: get the pairing right and even simple pieces look intentional.',
      'Start with the foolproof combinations, then use WearMix previews to test your specific garments.',
    ],
    sections: [
      {
        heading: 'Combinations that almost always work',
        paragraphs: [
          'White shirt with almost any trouser; light blue shirt with navy, grey or beige; navy shirt with beige or white trousers. These sit in the same value family or contrast cleanly, which is why they read as “correct”.',
        ],
        bullets: [
          'White shirt + navy, charcoal, beige or denim trousers',
          'Light blue shirt + navy or stone trousers',
          'Beige/cream shirt + brown, olive or denim trousers',
          'Navy shirt + white or beige trousers',
        ],
      },
      {
        heading: 'Pairings to preview carefully',
        paragraphs: [
          'Black shirt with black trousers can look sharp or flat depending on texture — satin vs cotton separates them. Two similar pastels washed together can also read as a mistake. Previewing the exact fabrics together removes the guesswork.',
        ],
      },
      {
        heading: 'Let shoes and belt settle arguments',
        paragraphs: [
          'When shirt and trousers are close in tone, contrast from shoes and a belt creates a deliberate gradient. Brown leather warms cool palettes; black sharpens light ones.',
        ],
      },
    ],
    faqs: [
      {
        question: 'What colour trousers go with a white shirt?',
        answer: 'Almost anything: navy and charcoal for formal settings, beige or olive for relaxed polish, dark denim for casual days.',
      },
      {
        question: 'Can I wear a navy shirt with black trousers?',
        answer: 'Yes, provided the pieces differ in texture or finish. Preview the combination in WearMix with your actual garments to check the read.',
      },
    ],
    relatedFeatureSlug: 'mens-outfit-ideas',
  },
  {
    slug: 'how-to-recreate-pinterest-outfits',
    title: 'How to Recreate Pinterest Outfits With Your Own Clothes',
    metaTitle: 'How to Recreate Pinterest Outfits With Clothes You Own | WearMix',
    metaDescription:
      'Turn saved Pinterest outfit ideas into real looks: copy the colour palette, substitute equivalent pieces from your wardrobe, and preview the recreation in WearMix.',
    keywords: ['recreate pinterest outfits', 'pinterest outfit ideas', 'copy pinterest outfits'],
    summary: 'Copy the palette and silhouette — not the exact products — and rebuild pins from your closet.',
    image: '/features/web/pinterest-outfit-ideas.jpg',
    imageAlt: 'Moodboard collage of outfit inspiration photos with a denim jacket, striped shirt, pleated skirt, sneakers and a shoulder bag',
    intro: [
      'Pinterest outfits fail in real life for a predictable reason: people copy products instead of the formula. The formula is palette plus silhouette plus one anchor piece — and your wardrobe usually already contains all three.',
      'Here is how to translate a saved pin into a wearable outfit.',
    ],
    sections: [
      {
        heading: 'Read the pin’s formula',
        paragraphs: [
          'Name the palette (mostly neutrals? one loud accent?), the silhouette (oversized top, tailored bottom) and the anchor (the trench, the pleated skirt, the loafers). Write the formula down before hunting equivalents.',
        ],
      },
      {
        heading: 'Substitute equivalents, not dupes',
        paragraphs: [
          'Your beige blazer stands in for theirs. Your straight jeans stand in for theirs. Equivalence is about role and colour, not brand or exact cut — and near-equivalents look intentional in real life.',
        ],
        bullets: [
          'Palette first, silhouette second, exact item last',
          'One anchor piece carries the look; the rest can be basics',
          'If recreation needs 4+ new purchases, choose a different pin',
        ],
      },
      {
        heading: 'Preview, then save the recreation',
        paragraphs: [
          'Assemble the equivalents in WearMix and preview the complete combination. Saved recreations become repeatable outfits — the board finally turns into a wardrobe.',
        ],
      },
    ],
    faqs: [
      {
        question: 'How do I copy a Pinterest outfit without buying everything?',
        answer: 'Extract the palette and silhouette, then substitute equivalent pieces you own. Preview the combination to check it reads the same way in real life.',
      },
      {
        question: 'Why do recreated outfits look different in person?',
        answer: 'Fit, fabric drape and colour temperature differ from the photo. Previewing your actual garments catches most mismatches before you wear them.',
      },
    ],
    relatedFeatureSlug: 'pinterest-outfit-ideas',
  },
];

export function getStyleGuide(slug: string): StyleGuide | undefined {
  return STYLE_GUIDES.find((guide) => guide.slug === slug);
}

export function styleGuidePath(guide: StyleGuide): string {
  return `/style-guides/${guide.slug}`;
}
