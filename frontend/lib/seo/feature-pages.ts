/**
 * Single source of truth for the public SEO feature pages under /features.
 * The hub page, the per-slug pages, the home-page "outfit ideas" section,
 * the footer and the sitemap all render from this list, so every search
 * landing page stays linked from the rest of the site.
 */

export interface FeatureFaq {
  question: string;
  answer: string;
}

export interface FeatureHighlight {
  title: string;
  body: string;
}

export interface FeaturePage {
  slug: string;
  /** Short label used for cards and internal-link anchor text. */
  navLabel: string;
  eyebrow: string;
  h1: string;
  metaTitle: string;
  metaDescription: string;
  keywords: string[];
  /** One-sentence summary for cards and listings. */
  summary: string;
  intro: string[];
  highlights: FeatureHighlight[];
  tipsTitle: string;
  tips: string[];
  image: string;
  imageAlt: string;
  faqs: FeatureFaq[];
  /** Priority in sitemaps (0–1). */
  priority: number;
}

export const FEATURE_PAGES: FeaturePage[] = [
  {
    slug: 'ai-outfit-suggestions',
    navLabel: 'AI outfit suggestions',
    eyebrow: 'AI stylist',
    h1: 'AI outfit suggestions from clothes you already own',
    metaTitle: 'AI Outfit Suggestions From Your Own Wardrobe | WearMix',
    metaDescription:
      'Type the occasion, get outfit ideas. WearMix is an AI outfit generator that suggests looks from the clothes you already own — not a shopping list.',
    keywords: [
      'ai outfit suggestions',
      'ai outfit generator',
      'ai stylist app',
      'outfit ideas generator',
      'what should i wear today ai',
      'ai wardrobe assistant',
      'virtual stylist',
    ],
    summary:
      'Get outfit suggestions for work, dates, weddings and everyday life — generated from clothes you already own.',
    intro: [
      'Most outfit apps show you clothes you do not own. WearMix works the other way around: photograph your wardrobe once, and the AI suggests combinations from pieces already hanging in your closet.',
      'Tell WearMix where you are going — office, a date, a wedding, a weekend trip — and it pairs your items by colour, category and style, then lets you preview, swap and save the looks you like.',
    ],
    highlights: [
      {
        title: 'Built from your closet',
        body: 'Suggestions use your actual shirts, trousers, dresses and shoes, so every idea is wearable today without buying anything.',
      },
      {
        title: 'Occasion-first answers',
        body: 'Describe the moment — first date, job interview, family function — and get looks matched to the occasion, not random trends.',
      },
      {
        title: 'Learns from your ratings',
        body: 'Rate the looks you like and dislike, and future suggestions lean toward the styles that genuinely work for you.',
      },
      {
        title: 'Preview before you wear',
        body: 'See the full combination together and swap individual pieces until the outfit feels right.',
      },
    ],
    tipsTitle: 'Get better AI suggestions',
    tips: [
      'Add your everyday basics first — shirts, trousers, jeans and shoes generate the most combinations.',
      'Be specific about the occasion, venue and weather when you ask for a look.',
      'Rate every suggestion, even quickly: likes and dislikes train your personal style profile.',
      'Save the winners to your outfit history so good looks are one tap away next time.',
    ],
    image: '/features/web/ai-outfit-suggestions.jpg',
    imageAlt: 'Neutral outfit flat lay with a cream knit sweater, beige tailored trousers, white sneakers, sunglasses and a brown handbag',
    faqs: [
      {
        question: 'Is the AI outfit generator free?',
        answer:
          'Yes, you can create a WearMix account and start digitizing your wardrobe for free. AI features run on a free allowance, and inviting friends who join can earn additional uses.',
      },
      {
        question: 'Do I need to buy new clothes to use the suggestions?',
        answer:
          'No. WearMix suggests outfits from the clothes you already own. Shopping links are not the point — wearing your existing wardrobe better is.',
      },
      {
        question: 'Can it suggest outfits for specific events?',
        answer:
          'Yes. Occasions such as dates, office days, weddings, parties and travel are exactly what WearMix is built for — describe the event and review combinations from your closet.',
      },
    ],
    priority: 0.9,
  },
  {
    slug: 'date-outfit-ideas',
    navLabel: 'Date outfit ideas',
    eyebrow: 'Outfit ideas',
    h1: 'Date outfit ideas: what to wear on a date',
    metaTitle: 'Date Outfit Ideas — What to Wear on a Date for Him & Her | WearMix',
    metaDescription:
      'Searching for a shirt for a date or a first-date outfit? Get date outfit ideas for men and women built from clothes you already own, and preview the look first.',
    keywords: [
      'date outfit ideas',
      'what to wear on a date',
      'first date outfit ideas',
      'shirts for date for men',
      'shirt for date night',
      'date outfit ideas for men',
      'date outfit ideas for women',
      'casual date outfit',
      'dinner date outfit ideas',
      'what to wear on a first date',
    ],
    summary:
      'First-date and date-night looks for men and women, including shirt combinations that actually work.',
    intro: [
      'A great date outfit is usually already in your wardrobe — it just needs the right combination. WearMix helps you find it: digitize your shirts, trousers, dresses and shoes, then try the combinations that suit the plan.',
      'Whether you are picking a shirt for a date, planning a casual coffee outfit or dressing for a dinner, WearMix turns "nothing to wear" into a shortlist of looks you can preview before you commit.',
    ],
    highlights: [
      {
        title: 'For him: the shirt question, answered',
        body: 'Pair a clean, well-fitted shirt with tailored trousers or dark jeans and minimal shoes — then preview alternatives (tucked, layered, short-sleeve) instead of guessing in the mirror.',
      },
      {
        title: 'For her: comfortable and confident',
        body: 'Build date looks around pieces you already feel good in — a dress you trust, a knit-and-skirt pairing, or polished casual separates — and swap until it clicks.',
      },
      {
        title: 'Matched to the plan',
        body: 'Coffee on a Sunday and dinner on Friday call for different outfits. Describe the occasion and get combinations that fit the setting, not a costume.',
      },
      {
        title: 'Preview, then decide',
        body: 'See the whole outfit together before you get dressed, compare two options side by side, and save the winner.',
      },
    ],
    tipsTitle: 'Date outfit rules that actually help',
    tips: [
      'Choose one focus piece — the shirt, the dress, the shoes — and keep everything else simple.',
      'Pick shoes you can comfortably walk in; confidence reads better than brand logos.',
      'Make sure everything is clean, fitted and photographable — check the full combination in preview.',
      'Have a backup look saved in WearMix so a last-minute change takes two minutes, not twenty.',
    ],
    image: '/wearmix-fashion-images/web/date-night-outfit.jpg',
    imageAlt: 'Date night outfit flat lay with a black satin blouse, black tailored trousers, pointed heels, a handbag and gold jewellery',
    faqs: [
      {
        question: 'What shirt should a man wear on a date?',
        answer:
          'A clean, well-fitted button-down shirt (or a neat knit for casual plans) with tailored trousers or dark, unstained jeans is a reliable choice. Avoid loud prints and gym wear, and preview the combination with your shoes before deciding.',
      },
      {
        question: 'What should a woman wear on a first date?',
        answer:
          'Something comfortable that you already know you like — for example a dress you have worn before, or polished separates with shoes you can walk in. The goal is to look like yourself on a good day, not someone else.',
      },
      {
        question: 'How can WearMix help me get ready for a date?',
        answer:
          'Add your clothes to WearMix, ask for date-appropriate combinations, preview them together, swap pieces you do not like, and save the final look so you are ready on time without the wardrobe chaos.',
      },
    ],
    priority: 0.95,
  },
  {
    slug: 'pinterest-outfit-ideas',
    navLabel: 'Pinterest outfit ideas',
    eyebrow: 'Outfit ideas',
    h1: 'Pinterest outfit ideas, recreated with your own clothes',
    metaTitle: 'Pinterest Outfit Ideas — Recreate Saved Looks With Your Own Clothes | WearMix',
    metaDescription:
      'Love Pinterest outfit ideas but never wear them? WearMix helps you recreate saved Pinterest looks using clothes you already own — no shopping haul required.',
    keywords: [
      'pinterest outfit ideas',
      'outfit ideas pinterest',
      'pinterest outfit board',
      'recreate pinterest outfits',
      'aesthetic outfit ideas',
      'clean girl outfit ideas',
      'old money outfit aesthetic',
      'pinterest fashion ideas',
    ],
    summary:
      'Turn saved Pinterest boards into wearable outfits using pieces already in your closet.',
    intro: [
      'Pinterest boards overflow with outfit inspiration — clean-girl neutrals, old-money tailoring, streetwear layers, minimal capsule looks. The hard part was never finding ideas; it is recreating them with what you own.',
      'WearMix closes that gap. Digitize your wardrobe, then rebuild the looks you saved — same colour palette, same silhouette, same vibe — from pieces already in your closet.',
    ],
    highlights: [
      {
        title: 'Boards become outfits',
        body: 'Translate a saved pin into a real combination: the blazer, the wide-leg trouser, the loafers — yours, not a lookalike you have to buy.',
      },
      {
        title: 'Copy the palette, not the product',
        body: 'Pinterest looks work because of colour stories. WearMix matches your pieces to the palette of the look you saved.',
      },
      {
        title: 'Aesthetics, made wearable',
        body: 'Clean-girl, quiet luxury, Y2K, streetwear — preview whether an aesthetic actually suits your clothes and your life before committing.',
      },
      {
        title: 'Save what works',
        body: 'Finished a recreation you love? Save it to your outfit history and reuse it whenever that mood strikes.',
      },
    ],
    tipsTitle: 'Turn a saved pin into a real outfit',
    tips: [
      'Start from one anchor piece in the pin — a trench coat, a knit set, a pleated skirt — and build around it.',
      'Match colours first, then silhouette; near-enough pieces read as the same look in real life.',
      'Photograph every item you recreate with in WearMix, so the combination is saved and repeatable.',
      'Skip pins that require five new purchases. The best recreations use what you already have.',
    ],
    image: '/features/web/pinterest-outfit-ideas.jpg',
    imageAlt: 'Moodboard collage of outfit inspiration photos including a denim jacket, striped shirt, pleated skirt, sneakers and a shoulder bag',
    faqs: [
      {
        question: 'Can I recreate a Pinterest outfit without buying anything?',
        answer:
          'Usually, yes — most pins are built from basics you already own, like a white shirt, jeans, a blazer and loafers. WearMix helps you find the closest equivalents in your closet and preview the combination.',
      },
      {
        question: 'Why do Pinterest outfits not work when I try them?',
        answer:
          'Fit, colour temperature and proportions matter more than the exact product. Recreating with your own clothes — and previewing the result — shows what transfers to real life and what only works in a photo.',
      },
      {
        question: 'Does WearMix import my Pinterest boards?',
        answer:
          'No import is needed. Use your saved pins as inspiration, digitize the pieces you own, and rebuild the looks inside WearMix.',
      },
    ],
    priority: 0.9,
  },
  {
    slug: 'digital-wardrobe',
    navLabel: 'Digital wardrobe app',
    eyebrow: 'Feature',
    h1: 'Digital wardrobe: your closet, organized by AI',
    metaTitle: 'Digital Wardrobe App — Organize Your Closet With AI | WearMix',
    metaDescription:
      'WearMix is a digital wardrobe and virtual closet organizer. Photograph your clothes, search your closet by colour or category, and plan outfits from what you own.',
    keywords: [
      'digital wardrobe app',
      'virtual closet app',
      'closet organizer app',
      'wardrobe management app',
      'digitize your closet',
      'online wardrobe organizer',
      'my wardrobe app',
    ],
    summary:
      'Photograph your clothes once and turn your physical closet into a searchable digital wardrobe.',
    intro: [
      'A digital wardrobe is a searchable copy of your real closet. Every garment gets a photo, a category, colours and tags — so finding "the black blazer" takes seconds, even if it is buried behind winter knitwear.',
      'WearMix builds that digital closet automatically from photos, then layers outfit suggestions, history and analytics on top: what you wear, what you ignore, and what you actually need.',
    ],
    highlights: [
      {
        title: 'Search like a photo album',
        body: 'Filter by colour, category, fabric or season and scroll visuals — no more digging through rails to find one piece.',
      },
      {
        title: 'Tags without the typing',
        body: 'AI reads each item photo and suggests attributes, so digitizing a closet is a photo session, not a spreadsheet project.',
      },
      {
        title: 'See your real wardrobe clearly',
        body: 'Analytics show your most-worn pieces, forgotten favourites and duplicate purchases hiding in plain sight.',
      },
      {
        title: 'Portable anywhere',
        body: 'Your digital closet lives in the browser, so it works on your phone in a store or while packing for a trip.',
      },
    ],
    tipsTitle: 'Digitize a wardrobe in one sitting',
    tips: [
      'Work category by category — shirts, then trousers, then shoes — so nothing gets skipped.',
      'Use plain backgrounds and good light; clearer photos mean cleaner automatic tags.',
      'Add only the pieces you genuinely wear; a lean digital wardrobe is easier to style from.',
      'Revisit analytics monthly to spot gaps before you shop for duplicates.',
    ],
    image: '/wearmix-fashion-images/web/digital-wardrobe-grid.jpg',
    imageAlt: 'Organized wardrobe flat lay with folded shirts, sweaters, jackets, trousers, shoes and handbags arranged by category',
    faqs: [
      {
        question: 'What is a digital wardrobe app?',
        answer:
          'It is an app that stores photos and details of the clothes you own, so you can browse, search and combine your closet digitally instead of physically pulling everything out.',
      },
      {
        question: 'Is WearMix a virtual closet organizer?',
        answer:
          'Yes. WearMix organizes your clothes into a virtual closet with categories, colours and tags, then suggests outfits and tracks what you wear.',
      },
      {
        question: 'How long does it take to digitize a closet?',
        answer:
          'Most people finish the pieces they wear weekly in one photo session. Start with favourites and basics — you can add the rest any time.',
      },
    ],
    priority: 0.9,
  },
  {
    slug: 'virtual-try-on',
    navLabel: 'Virtual try-on',
    eyebrow: 'Feature',
    h1: 'Virtual try-on: try before you buy, preview before you wear',
    metaTitle: 'Virtual Try-On & Outfit Preview — Try Before You Buy | WearMix',
    metaDescription:
      'Preview outfit combinations with virtual try-on in WearMix. Mix wardrobe pieces, compare looks, and try before you buy or wear — no dressing-room guessing.',
    keywords: [
      'virtual try on outfits',
      'try before you buy clothes',
      'outfit preview app',
      'virtual fitting room',
      'see outfit before wearing',
      'try on clothes online',
    ],
    summary:
      'Preview outfit combinations before you wear them — try before you buy and before you head out.',
    intro: [
      'The most useful virtual try-on is not a magic mirror — it is seeing your own clothes combined before you commit. WearMix previews full combinations from your wardrobe so you can compare, swap and decide.',
      'Use it to test a new purchase against what you own before you return it, or simply to check a date-night combination before the mirror marathon starts.',
    ],
    highlights: [
      {
        title: 'Full combinations, not single items',
        body: 'Preview top, bottom, layer and shoes together — the way an outfit is actually judged.',
      },
      {
        title: 'Try before you buy',
        body: 'Check a potential purchase against your digitized wardrobe first: does it pair with five things you own, or zero?',
      },
      {
        title: 'Compare alternatives',
        body: 'Keep the shirt version and the knit version side by side, then save the winner to your history.',
      },
      {
        title: 'No physical trial-and-error',
        body: 'Skip pulling six outfits onto the bed. Combine pieces digitally and get dressed once.',
      },
    ],
    tipsTitle: 'Get the most from outfit previews',
    tips: [
      'Preview with the exact shoes you will wear — they change the whole read of an outfit.',
      'Compare two versions that differ in one piece; small swaps are easier to judge.',
      'Photograph garments on plain backgrounds so previews stay clean.',
      'Save confirmed combinations so "the good one" is never lost again.',
    ],
    image: '/features/web/virtual-try-on.jpg',
    imageAlt: 'Individual wardrobe essentials on a white background: cream knit sweater, white shirt, denim jacket, beige trousers, sneakers, handbag, sunglasses and a gold watch',
    faqs: [
      {
        question: 'What is virtual try-on in WearMix?',
        answer:
          'WearMix previews complete outfit combinations built from your own wardrobe pieces, so you can see how items work together before wearing them.',
      },
      {
        question: 'Can I use it to try before I buy?',
        answer:
          'Yes — digitize what you own, then test whether a new piece would genuinely combine with your wardrobe before you keep it.',
      },
      {
        question: 'Is virtual try-on free in WearMix?',
        answer:
          'You can join free and start digitizing your wardrobe. AI features run on a free allowance, and inviting friends can earn more.',
      },
    ],
    priority: 0.85,
  },
  {
    slug: 'outfit-planner',
    navLabel: 'Outfit planner',
    eyebrow: 'Feature',
    h1: 'Outfit planner: plan what to wear all week',
    metaTitle: 'Outfit Planner App — Plan What to Wear This Week | WearMix',
    metaDescription:
      'Plan outfits for the week ahead with WearMix. Save looks, reuse favourites, check the weather and occasion, and never face an empty-closet morning again.',
    keywords: [
      'outfit planner app',
      'weekly outfit planner',
      'what to wear today',
      'daily outfit planner',
      'plan my outfits',
      'outfit organizer',
    ],
    summary:
      'Plan a week of outfits in minutes, save favourites and end last-minute panic dressing.',
    intro: [
      'Decision fatigue is real, and mornings are the worst time to spend it. An outfit planner moves the thinking to Sunday evening: a week of looks, chosen calmly, from clothes you own.',
      'WearMix saves your combinations, tracks what you actually wore, and resurfaces favourites — so planning next week starts from a history of outfits that already worked.',
    ],
    highlights: [
      {
        title: 'A week in one sitting',
        body: 'Lay out work, workout, date and rest-day looks in minutes instead of improvising daily.',
      },
      {
        title: 'Reuse your winners',
        body: 'Saved outfits and rated looks become your reliable rotation — no need to invent from scratch.',
      },
      {
        title: 'Occasion and season aware',
        body: 'Plan around events and weather, and keep summer pieces out of December combinations.',
      },
      {
        title: 'History that teaches you',
        body: 'See what you wore most, what flopped, and which pieces deserve a rest.',
      },
    ],
    tipsTitle: 'Plan a week that survives Monday',
    tips: [
      'Plan only the days with fixed plans first; keep two wild-card looks ready.',
      'Anchor each day on one comfortable base piece you trust.',
      'Schedule the outfit you least want to wear early — future you will thank you.',
      'Review last week’s history before planning: repeats are a feature, not a failure.',
    ],
    image: '/features/web/outfit-planner.jpg',
    imageAlt: 'Four planned outfits laid out in panels: a casual hoodie look, an office blazer look, a lilac evening dress and a relaxed shirt outfit',
    faqs: [
      {
        question: 'What is an outfit planner app?',
        answer:
          'An outfit planner helps you choose and save clothing combinations in advance — typically for the week — so getting dressed each morning is fast and deliberate.',
      },
      {
        question: 'How does WearMix help with daily outfits?',
        answer:
          'WearMix stores your wardrobe, suggests combinations for your occasions, saves the looks you choose, and builds your outfit history for easy reuse.',
      },
      {
        question: 'Can I plan outfits for events and trips?',
        answer:
          'Yes. Build combinations for specific occasions — weddings, workweeks, holidays — and reuse them whenever a similar event comes up.',
      },
    ],
    priority: 0.85,
  },
  {
    slug: 'casual-outfit-ideas',
    navLabel: 'Casual outfit ideas',
    eyebrow: 'Outfit ideas',
    h1: 'Casual outfit ideas that still look put-together',
    metaTitle: 'Casual Outfit Ideas for Men & Women — Everyday Looks | WearMix',
    metaDescription:
      'Casual outfit ideas built from clothes you own: knit-and-jeans combinations, relaxed shirt outfits and comfortable everyday looks that still look intentional.',
    keywords: [
      'casual outfit ideas',
      'casual outfits for women',
      'casual outfits for men',
      'everyday outfit ideas',
      'comfortable casual outfits',
      'weekend outfit ideas',
      'relaxed outfit ideas',
    ],
    summary:
      'Comfortable everyday combinations — knits with jeans, relaxed shirts and sneakers — that still look intentional.',
    intro: [
      'Casual does not have to mean careless. The best everyday outfits are simple formulas repeated well: a knit with clean jeans, a relaxed shirt over tailored trousers, sneakers that match everything.',
      'WearMix digitizes your casual pieces and previews the combinations, so your default rotation feels fresh without buying a new default wardrobe.',
    ],
    highlights: [
      {
        title: 'Knit-and-jeans, upgraded',
        body: 'A cream knit, straight jeans and clean sneakers is a uniform that works — preview it with a bag, cap or sunglasses to finish the read.',
      },
      {
        title: 'Relaxed shirt outfits',
        body: 'An overshirt or camp shirt over a tee and chinos covers errands-to-lunch without effort. WearMix pairs your exact pieces.',
      },
      {
        title: 'Comfort you can plan',
        body: 'Save three casual looks you trust and rotate them deliberately instead of defaulting to whatever is on the chair.',
      },
      {
        title: 'Weekend to weekday crossover',
        body: 'Pieces that work on Saturday often work on casual Friday too — WearMix surfaces those combinations.',
      },
    ],
    tipsTitle: 'Casual outfit habits',
    tips: [
      'Keep sneakers clean and trousers pressed lightly — small details carry casual outfits.',
      'Stick to a relaxed palette (cream, denim, olive, beige) so everything combines easily.',
      'Preview the full look including bag and shoes before you leave.',
      'Save your best casual combination in WearMix and reuse it without thinking.',
    ],
    image: '/features/web/casual-outfit-ideas.jpg',
    imageAlt: 'Casual outfit flat lay with a cream knit sweater, blue jeans, white sneakers, a cap, sunglasses and a small shoulder bag',
    faqs: [
      {
        question: 'What are easy casual outfit ideas?',
        answer:
          'A knit sweater with jeans and sneakers, a relaxed shirt over a tee with chinos, or a simple dress with a denim jacket all work. WearMix builds these formulas from your own clothes.',
      },
      {
        question: 'How do I look put-together in casual clothes?',
        answer:
          'Fit and finish matter more than formality: clean shoes, a tidy hem and one considered accessory turn basics into a deliberate outfit. Previewing the combination first helps.',
      },
      {
        question: 'Can WearMix plan my everyday outfits?',
        answer:
          'Yes. Digitize your casual pieces, save combinations you like, and plan the week so getting dressed takes minutes.',
      },
    ],
    priority: 0.85,
  },
  {
    slug: 'office-outfit-ideas',
    navLabel: 'Office outfit ideas',
    eyebrow: 'Outfit ideas',
    h1: 'Office outfit ideas from clothes you already own',
    metaTitle: 'Office Outfit Ideas — Work Outfits From Your Own Wardrobe | WearMix',
    metaDescription:
      'Office outfit ideas without a shopping spree. Build business-casual and work looks from your existing wardrobe, preview them, and plan the week.',
    keywords: [
      'office outfit ideas',
      'work outfit ideas',
      'what to wear to office',
      'business casual outfit ideas',
      'professional outfit ideas',
      'office wear for women',
      'office wear for men',
    ],
    summary:
      'Office and business-casual outfit ideas built from your existing work wardrobe.',
    intro: [
      'Most workweeks run on a small cast of trusted pieces. WearMix helps you rotate them properly: digitize your office wardrobe, then build fresh combinations from the same blazers, shirts, trousers and shoes.',
      'From business casual Mondays to presentation-day polish, preview weekday looks in advance and stop wearing the same three outfits on rotation by accident.',
    ],
    highlights: [
      {
        title: 'Business casual, decoded',
        body: 'Combine shirts, knits, blazers and tailored trousers you already own into polished weekday looks.',
      },
      {
        title: 'Meeting-ready in minutes',
        body: 'Save a "presentation" combination you trust, so important days never start with a closet crisis.',
      },
      {
        title: 'Rotate, do not repeat-by-accident',
        body: 'Outfit history shows what you wore this week, so your rotation feels intentional.',
      },
      {
        title: 'Weekend crossover',
        body: 'Pieces that pull double duty between office and weekend stretch your wardrobe further — WearMix surfaces those combinations.',
      },
    ],
    tipsTitle: 'Office outfit habits',
    tips: [
      'Keep a core palette (navy, white, charcoal, one accent) so everything combines easily.',
      'Preview Monday’s outfit on Sunday; five calm minutes beat five rushed ones.',
      'Photograph work pieces you forget you own — they become usable again once digitized.',
      'Rate office looks honestly; WearMix will learn your workplace-appropriate winners.',
    ],
    image: '/features/web/office-outfit-ideas.jpg',
    imageAlt: 'Office outfit flat lay with a camel blazer, white shirt, dark trousers and brown leather loafers',
    faqs: [
      {
        question: 'What can I wear to the office with clothes I already have?',
        answer:
          'Usually more than you think: a blazer over a tee, a shirt with tailored trousers, or a knit with a midi skirt all count as office-appropriate in most business-casual workplaces. WearMix previews your exact pieces.',
      },
      {
        question: 'How do I stop repeating the same office outfit?',
        answer:
          'Track what you wore in your outfit history and plan combinations ahead. Deliberate rotation feels fresh even when the pieces are familiar.',
      },
      {
        question: 'Does WearMix work for formal office dress codes?',
        answer:
          'Yes — digitize your formal pieces and build combinations for strict dress codes, then save the looks that meet the bar.',
      },
    ],
    priority: 0.85,
  },
  {
    slug: 'wedding-guest-outfit-ideas',
    navLabel: 'Wedding guest outfits',
    eyebrow: 'Outfit ideas',
    h1: 'Wedding guest outfit ideas without buying new',
    metaTitle: 'Wedding Guest Outfit Ideas — What to Wear as a Guest | WearMix',
    metaDescription:
      'Wedding guest outfit ideas from your own wardrobe. Build elegant guest looks, preview combinations, and skip the expensive one-wear purchase.',
    keywords: [
      'wedding guest outfit ideas',
      'what to wear to a wedding as a guest',
      'wedding guest dresses',
      'indian wedding guest outfit ideas',
      'wedding outfit ideas for women',
      'wedding outfit ideas for men',
    ],
    summary:
      'Wedding guest outfit ideas using pieces you own — elegant looks without the one-wear purchase.',
    intro: [
      'Wedding invitations should not require a shopping trip. Between festive sets, kurtas, sarees (if you own them), suits, blazers and occasion dresses, most guests already have a strong look — it just needs assembling.',
      'WearMix lets you build and preview guest combinations from your digitized wardrobe, so you can dress beautifully for the day and still wear every piece again.',
    ],
    highlights: [
      {
        title: 'Shop your closet first',
        body: 'Festive sets, occasion dresses and tailored suits you already own often beat a rushed rental or purchase.',
      },
      {
        title: 'Preview the full look',
        body: 'Combine outfit, layers and shoes digitally and check the balance before the big day.',
      },
      {
        title: 'Respect the dress code',
        body: 'Describe the venue and formality, then choose combinations that fit the invitation.',
      },
      {
        title: 'Reuse after the wedding',
        body: 'Saved combinations return for the next celebration — occasion wear finally earns its keep.',
      },
    ],
    tipsTitle: 'Guest outfit checklist',
    tips: [
      'Check the dress code and venue before choosing — garden and ballroom call for different shoes.',
      'Avoid head-to-toe white unless the couple says otherwise.',
      'Comfort matters: you will be standing, eating and dancing for hours.',
      'Preview the complete look, including jewellery-scale pieces you own, before deciding.',
    ],
    image: '/wearmix-fashion-images/web/inspiration-wedding.jpg',
    imageAlt: 'Wedding guest outfit with a blush embroidered drape, embellished clutch, ornate earrings and embellished flat shoes',
    faqs: [
      {
        question: 'Can I wear something from my own wardrobe to a wedding?',
        answer:
          'Absolutely. A well-styled outfit you already own — with the right shoes and finishing touches — looks intentional and polished, and avoids an expensive one-wear purchase.',
      },
      {
        question: 'How do I build a wedding guest look in WearMix?',
        answer:
          'Digitize your occasion pieces, ask for guest-appropriate combinations, preview full looks, swap pieces, and save the final combination for the event.',
      },
      {
        question: 'What should wedding guests avoid wearing?',
        answer:
          'Avoid all-white outfits (unless invited to wear them), anything you cannot comfortably move or sit in, and last-minute outfits you have never previewed together.',
      },
    ],
    priority: 0.8,
  },
  {
    slug: 'mens-outfit-ideas',
    navLabel: "Men's outfit ideas",
    eyebrow: 'Outfit ideas',
    h1: "Men's outfit ideas for work, dates and weekends",
    metaTitle: "Men's Outfit Ideas — Build Looks From Your Wardrobe | WearMix",
    metaDescription:
      "Men's outfit ideas for the office, dates, weddings and weekends — built from shirts, trousers and shoes you already own. Preview every combination first.",
    keywords: [
      'mens outfit ideas',
      'men outfit ideas casual',
      'what to wear for men',
      'men fashion outfit ideas',
      'simple outfits for men',
      'men date outfit ideas',
      'men office outfit ideas',
    ],
    summary:
      "Men's outfit ideas for work, dates, weekends and events, built from your own wardrobe.",
    intro: [
      'Most men own more combinations than they use. The issue is rarely the clothes — it is remembering what pairs with what. WearMix digitizes your shirts, trousers, knits, jackets and shoes, then builds the combinations for you.',
      'From a shirt for date night to a full office week, preview every look before you wear it and build a small rotation of outfits that always work.',
    ],
    highlights: [
      {
        title: 'Shirts, finally paired properly',
        body: 'See which trousers, layers and shoes each shirt works with — and which combinations to retire.',
      },
      {
        title: 'Capsule thinking, zero effort',
        body: 'A tight set of basics in navy, white, grey and olive combines into weeks of outfits. WearMix shows you the math.',
      },
      {
        title: 'Every occasion covered',
        body: 'Office, dates, weddings, travel days and lazy Sundays — describe the occasion and get matching looks.',
      },
      {
        title: 'Fewer, better purchases',
        body: 'Analytics highlight gaps ("you need one versatile layer") instead of duplicate shirts you will never wear.',
      },
    ],
    tipsTitle: "Men's outfit basics",
    tips: [
      'Fit beats labels: a plain, well-fitted shirt outperforms a loud branded one.',
      'Own three shoe types — minimal sneakers, loafers, formal shoes — and most outfits solve themselves.',
      'Preview the whole combination; socks and shoes included in spirit if not in frame.',
      'Save five go-to looks in WearMix and rotate them confidently.',
    ],
    image: '/features/web/mens-outfit-ideas.jpg',
    imageAlt: 'Men’s outfit flat lay with a camel blazer, white shirt, dark trousers, leather loafers, belt and watch',
    faqs: [
      {
        question: 'How do I build better outfits with clothes I already own?',
        answer:
          'Digitize your wardrobe in WearMix, then explore combinations by occasion. Previewing full looks — not single items — is the fastest way to find pairings you had not tried.',
      },
      {
        question: 'What are easy outfit formulas for men?',
        answer:
          'Shirt + tailored trousers + loafers, knit + jeans + sneakers, and blazer + tee + chinos cover most of the week. WearMix applies formulas to your actual pieces.',
      },
      {
        question: 'Can WearMix help with men’s date and office outfits?',
        answer:
          'Yes — both are core occasions. Describe the plan and review combinations from your closet before you get dressed.',
      },
    ],
    priority: 0.85,
  },
  {
    slug: 'womens-outfit-ideas',
    navLabel: "Women's outfit ideas",
    eyebrow: 'Outfit ideas',
    h1: "Women's outfit ideas for every day and occasion",
    metaTitle: "Women's Outfit Ideas — Build Looks From Your Wardrobe | WearMix",
    metaDescription:
      "Women's outfit ideas for work, dates, parties and everyday life — built from clothes you already own. Preview combinations and save looks you love.",
    keywords: [
      'womens outfit ideas',
      'outfit ideas for women',
      'women fashion outfit ideas',
      'cute outfit ideas',
      'everyday outfits for women',
      'women date outfit ideas',
      'party outfit ideas for women',
      'capsule wardrobe women',
    ],
    summary:
      "Women's outfit ideas for work, dates, parties and everyday life — from your own closet.",
    intro: [
      'A full closet and "nothing to wear" can absolutely coexist — usually because the combinations were never the problem, the visibility was. WearMix digitizes your dresses, sets, knits, skirts and shoes so you can see and combine everything you own.',
      'Build date looks, office outfits, party combinations and everyday uniforms from your real wardrobe, preview them together, and save the ones that make you feel most like yourself.',
    ],
    highlights: [
      {
        title: 'Rediscover forgotten pieces',
        body: 'Digitizing surfaces the dress behind the coats and the top still wearing its tag — suddenly the closet feels bigger.',
      },
      {
        title: 'Mix beyond the set',
        body: 'Separate co-ord sets, pair a festive skirt with a plain knit, layer a dress over a tee — preview combinations you would not have tried side by side.',
      },
      {
        title: 'Occasion to occasion',
        body: 'Work, dates, weddings, vacations: describe the moment and get looks from your own clothes.',
      },
      {
        title: 'Capsule-friendly',
        body: 'See which pieces combine the most — and shop only for true gaps, not duplicates.',
      },
    ],
    tipsTitle: "Women's outfit habits",
    tips: [
      'Preview with the shoes and bag you will actually carry — they finish the read of an outfit.',
      'Save three "instant" looks (work, date, weekend) so busy mornings never stall.',
      'Photograph new purchases into WearMix immediately, while pairing ideas are fresh.',
      'Rate looks you love; your future suggestions will lean into what works on you.',
    ],
    image: '/wearmix-fashion-images/web/homepage-hero.jpg',
    imageAlt: 'Neutral wardrobe essentials flat lay with a cream sweater, white shirt, denim jacket, beige trousers, sneakers, handbag and sunglasses',
    faqs: [
      {
        question: 'How can I get outfit ideas from my own wardrobe?',
        answer:
          'Add photos of your clothes to WearMix and explore combinations by occasion. You can preview full looks, swap pieces, and save favourites — no new shopping required.',
      },
      {
        question: 'Does WearMix work for capsule wardrobes?',
        answer:
          'Yes. A digitized capsule makes combinations visible, so you can confirm every piece earns its place and spot genuine gaps before buying.',
      },
      {
        question: 'Can it help with date and party outfits?',
        answer:
          'Yes — describe the occasion and WearMix will surface combinations from your clothes, which you can preview and refine before the event.',
      },
    ],
    priority: 0.85,
  },
];

export function getFeaturePage(slug: string): FeaturePage | undefined {
  return FEATURE_PAGES.find((page) => page.slug === slug);
}

export function featurePath(page: FeaturePage): string {
  return `/features/${page.slug}`;
}
