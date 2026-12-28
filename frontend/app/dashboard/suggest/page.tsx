'use client';

import { useState, useEffect, useCallback, useRef, Suspense } from 'react';
import { AdProcessingController } from '@/components/ads/AdProcessingController';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useSession } from 'next-auth/react';
import { useLocale, useTranslations } from 'next-intl';
import { Input } from '@/components/ui/input';
import {
  Shirt,
  Sparkles,
  RefreshCw,
  ThumbsUp,
  ThumbsDown,
  Cloud,
  Sun,
  CloudRain,
  Loader2,
  AlertCircle,
  Thermometer,
  Droplets,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  MapPin,
  Navigation,
  Wind,
  Cloudy,
  CloudSun,
  Snowflake,
  CalendarDays,
  CloudLightning,
  Lock,
  Unlock,
  Plus,
  X,
} from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Skeleton } from '@/components/ui/skeleton';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from '@/components/ui/collapsible';
import { ItemPicker } from '@/components/shared/item-picker';
import { VisualOutfitResults } from '@/components/visual-outfit-results';
import { OccasionChips } from '@/components/shared/occasion-chips';
import { useOccasionLabel, useWeatherConditionLabel, useTypeLabel } from '@/lib/hooks/use-translated-constants';
import { useItem } from '@/lib/hooks/use-items';
import { api } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { applySessionToken } from '@/lib/hooks/use-session-token';
import { ClothingTypeValue, CurrentWeather, Item, Outfit, OutfitItem, SuggestRequest } from '@/lib/types';
import { useWeather } from '@/lib/hooks/use-weather';
import { useUpdateUserProfile } from '@/lib/hooks/use-user';
import { useWardrobeProgress } from '@/lib/hooks/use-scan-credits';
import { queryKeys } from '@/lib/hooks/query-keys';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import {
  LOCATION_NAME_MAX_LENGTH,
  formatReverseGeocodedLocation,
  geolocationFailureKey,
  resolveTimezoneForCoordinates,
} from '@/lib/location';
import { usePreferences } from '@/lib/hooks/use-preferences';
import { cn, formatShortDate } from '@/lib/utils';
import { TempUnit, formatTemp, displayValue, toF, toCelsius } from '@/lib/temperature';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';

type Translator = (key: string, values?: Record<string, string | number>) => string;

const OVERRIDE_CONDITION_KEYS: Record<string, string> = {
  sunny: 'clear',
  cloudy: 'cloudy',
  rainy: 'rain',
};

// Weather condition to icon mapping
function getWeatherIcon(condition: string, isDay: boolean) {
  const c = condition.toLowerCase();
  if (c.includes('rain') || c.includes('drizzle')) return <CloudRain className="h-8 w-8" />;
  if (c.includes('snow')) return <Snowflake className="h-8 w-8" />;
  if (c.includes('thunder') || c.includes('storm')) return <CloudLightning className="h-8 w-8" />;
  if (c.includes('cloud') && c.includes('part')) return <CloudSun className="h-8 w-8" />;
  if (c.includes('cloud') || c.includes('overcast')) return <Cloudy className="h-8 w-8" />;
  return isDay ? <Sun className="h-8 w-8" /> : <Cloud className="h-8 w-8" />;
}

// Get time-based greeting key
function getGreetingKey(): string {
  const hour = new Date().getHours();
  if (hour < 12) return 'greeting.morning';
  if (hour < 17) return 'greeting.afternoon';
  return 'greeting.evening';
}

// Get weather-based outfit hint key
function getWeatherHintKey(weather: CurrentWeather): string {
  const temp = weather.temperature;
  const condition = weather.condition.toLowerCase();

  if (weather.precipitation_chance > 50) return 'weatherHints.rainy';
  if (temp < 10) return 'weatherHints.cold';
  if (temp < 18) return 'weatherHints.mild';
  if (temp > 28) return 'weatherHints.hot';
  if (condition.includes('wind')) return 'weatherHints.windy';
  return 'weatherHints.nice';
}

interface WeatherOverride {
  temperature: number;
  condition: 'sunny' | 'cloudy' | 'rainy';
}

function WeatherCard({ weather, isLoading, temperatureUnit, t }: { weather?: CurrentWeather; isLoading: boolean; temperatureUnit: TempUnit; t: Translator }) {
  const conditionLabel = useWeatherConditionLabel();
  const tSettings = useTranslations('settings');
  const describeError = useDescribeError();
  const updateUserProfile = useUpdateUserProfile({ toastsOwnErrors: true });
  const queryClient = useQueryClient();
  const [detectingLocation, setDetectingLocation] = useState(false);
  const [locationError, setLocationError] = useState<string | null>(null);
  const [autoAttempted, setAutoAttempted] = useState(false);

  // Detect from the browser (same flow as Settings): coords → timezone →
  // reverse-geocoded city name → saved to the profile so weather just works.
  const handleUseMyLocation = useCallback(() => {
    if (!navigator.geolocation) {
      setLocationError(tSettings('location.errors.geolocationUnsupported'));
      return;
    }
    setDetectingLocation(true);
    setLocationError(null);
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const lat = position.coords.latitude;
        const lon = position.coords.longitude;
        try {
          const timezone = await resolveTimezoneForCoordinates(lat, lon);
          let locationName: string | undefined;
          try {
            const response = await fetch(
              `https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lon}&format=json`,
            );
            if (response.ok) {
              locationName = formatReverseGeocodedLocation(await response.json());
            }
          } catch {
            // Coordinates alone are enough for weather-based suggestions.
          }
          await updateUserProfile.mutateAsync({
            location_lat: lat,
            location_lon: lon,
            location_name: locationName?.slice(0, LOCATION_NAME_MAX_LENGTH),
            timezone,
          });
          await queryClient.invalidateQueries({ queryKey: queryKeys.weather });
          toast.success(tSettings('location.saved'));
        } catch (error) {
          setLocationError(describeError(error, tSettings('location.errors.saveFailed')));
        } finally {
          setDetectingLocation(false);
        }
      },
      (error) => {
        setLocationError(tSettings(`location.errors.${geolocationFailureKey(error.code)}`));
        setDetectingLocation(false);
      },
      { enableHighAccuracy: true, timeout: 10000 },
    );
  }, [describeError, queryClient, tSettings, updateUserProfile]);

  // No saved location yet: try the browser once automatically.
  useEffect(() => {
    if (!isLoading && !weather && !autoAttempted) {
      setAutoAttempted(true);
      handleUseMyLocation();
    }
  }, [isLoading, weather, autoAttempted, handleUseMyLocation]);
  if (isLoading) {
    return (
      <Card className="overflow-hidden rounded-2xl border-border/60 bg-card/80 shadow-sm">
        <CardContent className="p-5 sm:p-6">
          <div className="flex items-center gap-4">
            <Skeleton className="h-16 w-16 rounded-full" />
            <div className="space-y-2">
              <Skeleton className="h-8 w-24" />
              <Skeleton className="h-4 w-32" />
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (!weather) {
    return (
      <Card className="overflow-hidden rounded-2xl border-border/60 bg-card/80 shadow-sm">
        <CardContent className="p-5 sm:p-6">
          <div className="flex items-center gap-4">
            <div className="h-14 w-14 rounded-full bg-muted flex items-center justify-center">
              <MapPin className="h-6 w-6 text-muted-foreground" />
            </div>
            <div>
              <p className="font-medium">{t('location.notSet')}</p>
              <p className="text-sm text-muted-foreground">
                {t('location.setDescription')}
              </p>
              <Button
                type="button"
                size="sm"
                className="mt-3"
                onClick={handleUseMyLocation}
                disabled={detectingLocation}
              >
                {detectingLocation ? (
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden="true" />
                ) : (
                  <Navigation className="mr-2 h-4 w-4" aria-hidden="true" />
                )}
                {tSettings('location.useMyLocation')}
              </Button>
              {locationError && (
                <p className="mt-2 text-sm text-destructive" role="alert">
                  {locationError}
                </p>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="overflow-hidden rounded-2xl border-border/60 bg-card/80 shadow-sm">
      <CardContent className="p-5 sm:p-6">
        <div className="flex items-start justify-between">
          <div className="flex items-center gap-4">
            <div className="h-14 w-14 rounded-full bg-muted flex items-center justify-center text-foreground">
              {getWeatherIcon(weather.condition, weather.is_day)}
            </div>
            <div>
              <div className="flex items-baseline gap-1">
              <span className="font-serif text-4xl font-semibold tracking-tight">{displayValue(weather.temperature, temperatureUnit)}</span>
                <span className="text-lg text-muted-foreground">{temperatureUnit === 'fahrenheit' ? '°F' : '°C'}</span>
              </div>
              <p className="text-sm text-muted-foreground">{conditionLabel(weather.condition)}</p>
            </div>
          </div>
          <div className="text-right text-sm text-muted-foreground space-y-1">
            <div className="flex items-center gap-1.5 justify-end">
              <Thermometer className="h-3.5 w-3.5" />
              <span>{t('weather.feelsLike', { temp: displayValue(weather.feels_like, temperatureUnit) })}</span>
            </div>
            <div className="flex items-center gap-1.5 justify-end">
              <Droplets className="h-3.5 w-3.5" />
              <span>{t('weather.rainChance', { chance: weather.precipitation_chance })}</span>
            </div>
            <div className="flex items-center gap-1.5 justify-end">
              <Wind className="h-3.5 w-3.5" />
              <span>{t('weather.windSpeed', { speed: Math.round(weather.wind_speed) })}</span>
            </div>
          </div>
        </div>
        <div className="mt-4 pt-4 border-t">
          <p className="text-sm text-muted-foreground">
            {t(getWeatherHintKey(weather))}
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

function WeatherOverrideSection({
  weather,
  onChange,
  temperatureUnit,
  t,
}: {
  weather: WeatherOverride | null;
  onChange: (weather: WeatherOverride | null) => void;
  temperatureUnit: TempUnit;
  t: Translator;
}) {
  const tc = useTranslations('constants.weatherConditions');
  const [isOpen, setIsOpen] = useState(false);
  const conditions = [
    { value: 'sunny', icon: <Sun className="h-4 w-4" /> },
    { value: 'cloudy', icon: <Cloud className="h-4 w-4" /> },
    { value: 'rainy', icon: <CloudRain className="h-4 w-4" /> },
  ] as const;

  return (
    <Collapsible open={isOpen} onOpenChange={setIsOpen}>
      <CollapsibleTrigger asChild>
        <button className="flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground transition-colors">
          <ChevronDown className={cn('h-4 w-4 transition-transform', isOpen && 'rotate-180')} />
          <span>{weather ? t('weatherOverride.active') : t('weatherOverride.overrideWeather')}</span>
          {weather && (
            <Badge variant="secondary" className="text-xs">
              {tc(OVERRIDE_CONDITION_KEYS[weather.condition])} {formatTemp(weather.temperature, temperatureUnit)}
            </Badge>
          )}
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent className="pt-4">
        <div className="space-y-4 p-4 rounded-lg bg-muted/50">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium">{t('weatherOverride.condition')}</span>
            {weather && (
              <Button variant="ghost" size="sm" onClick={() => onChange(null)}>
                {t('weatherOverride.reset')}
              </Button>
            )}
          </div>
          <div className="flex gap-2">
            {conditions.map((c) => (
              <button
                key={c.value}
                onClick={() =>
                  onChange({
                    temperature: weather?.temperature ?? 20,
                    condition: c.value,
                  })
                }
                className={cn(
                  'flex items-center gap-2 px-3 py-2 rounded-lg border transition-all',
                  weather?.condition === c.value
                    ? 'border-primary bg-primary/10 text-primary'
                    : 'border-muted bg-background hover:border-primary/50'
                )}
              >
                {c.icon}
                <span className="text-sm">{tc(OVERRIDE_CONDITION_KEYS[c.value])}</span>
              </button>
            ))}
          </div>
          {weather && (
            <div className="flex items-center gap-3">
              <span className="text-sm text-muted-foreground">{t('weatherOverride.temperature')}</span>
              <input
                type="range"
                min={temperatureUnit === 'fahrenheit' ? 14 : -10}
                max={temperatureUnit === 'fahrenheit' ? 104 : 40}
                value={temperatureUnit === 'fahrenheit' ? Math.round(toF(weather.temperature)) : weather.temperature}
                onChange={(e) => {
                  const raw = parseInt(e.target.value);
                  onChange({ ...weather, temperature: temperatureUnit === 'fahrenheit' ? Math.round(toCelsius(raw)) : raw });
                }}
                className="flex-1 accent-primary"
              />
              <span className="text-sm font-medium w-14 text-right">{formatTemp(weather.temperature, temperatureUnit)}</span>
            </div>
          )}
        </div>
      </CollapsibleContent>
    </Collapsible>
  );
}

function OutfitCard({
  outfit,
  baseItemId,
  temperatureUnit,
  t,
  onAccept,
  onReject,
  showActions = true,
  badgeLabel,
  lockedItemIds = [],
  onToggleLock,
  onChangeItem,
  tContext,
}: {
  outfit: Outfit;
  baseItemId?: string;
  temperatureUnit: TempUnit;
  t: Translator;
  onAccept?: () => void;
  onReject?: () => void;
  showActions?: boolean;
  badgeLabel?: string;
  lockedItemIds?: string[];
  onToggleLock?: (itemId: string) => void;
  onChangeItem?: (item: OutfitItem) => void;
  tContext?: Translator;
}) {
  const typeLabel = useTypeLabel();
  return (
    <Card className="mx-auto flex h-full w-full max-w-5xl flex-col overflow-hidden rounded-3xl border-border/60 bg-card/90 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-border/60 p-5 sm:p-7">
        <div className="min-w-0">
          <p className="eyebrow mb-2 flex items-center gap-2"><Sparkles className="h-3.5 w-3.5 text-primary" />{t('yourOutfit')}</p>
          <h2 className="max-w-3xl font-serif text-2xl font-semibold leading-tight tracking-tight sm:text-3xl">
            {outfit.reasoning || badgeLabel || t('yourOutfit')}
          </h2>
        </div>
        {badgeLabel && <Badge variant="outline" className="shrink-0 rounded-full px-3 py-1">{badgeLabel}</Badge>}
      </div>

      {outfit.highlights && outfit.highlights.length > 0 && (
        <div className="flex flex-wrap gap-2 px-5 pt-4 sm:px-7">
          {outfit.highlights.map((highlight, index) => (
            <span key={`${index}-${highlight}`} className="rounded-full bg-muted/80 px-3 py-1.5 text-xs text-muted-foreground">{highlight}</span>
          ))}
        </div>
      )}

      <CardContent className="flex flex-1 flex-col justify-between space-y-5 p-5 sm:p-7">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
          {outfit.items.map((item) => {
            const isBase = !!baseItemId && item.id === baseItemId;
            return (
              <div
                key={item.id}
                className={cn(
                  'group min-w-0 overflow-hidden rounded-2xl border border-border/50 bg-background transition-all duration-300 hover:-translate-y-0.5 hover:shadow-lg',
                  isBase && 'border-primary/40 ring-1 ring-primary/20'
                )}
              >
                <Link href={`/dashboard/wardrobe?item=${item.id}`} className="relative block aspect-[4/5] bg-muted/55">
                  {isBase && (
                    <Badge className="absolute left-2 top-2 z-10 rounded-full bg-background/90 px-2 py-0.5 text-[10px] text-foreground shadow-sm backdrop-blur hover:bg-background/90">
                      {t('baseItem.basePiece')}
                    </Badge>
                  )}
                  {item.thumbnail_url ? (
                    <Image
                      src={item.thumbnail_url}
                      alt={item.name || typeLabel(item.type)}
                      fill
                      className="object-contain p-3 transition-transform duration-500 group-hover:scale-[1.03]"
                      sizes="(max-width: 640px) 50vw, 33vw"
                    />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center bg-muted">
                      <Shirt className="h-8 w-8 text-muted-foreground/50" />
                    </div>
                  )}
                </Link>
                <div className="p-3">
                  <p className="truncate text-xs font-medium sm:text-sm">
                    {item.name || typeLabel(item.type)}
                  </p>
                  {item.layer_type && (
                    <Badge variant="secondary" className="text-[10px] capitalize mt-0.5">
                      {item.layer_type}
                    </Badge>
                  )}
                  {(onChangeItem || onToggleLock) && (
                    <div className="mt-2 flex items-center gap-1 border-t border-border/50 pt-2">
                      {onChangeItem && <Button type="button" size="sm" variant="ghost" className="h-7 min-w-0 flex-1 px-2 text-[11px]" onClick={() => onChangeItem(item)}>{t('baseItem.change')}</Button>}
                      {onToggleLock && <Button type="button" size="icon" variant="ghost" className="h-7 w-7 shrink-0" onClick={() => onToggleLock(item.id)} aria-label={tContext?.(lockedItemIds.includes(item.id) ? 'unlockPiece' : 'lockPiece')} title={tContext?.(lockedItemIds.includes(item.id) ? 'unlockPiece' : 'lockPiece')}>
                        {lockedItemIds.includes(item.id) ? <Lock className="h-3.5 w-3.5 text-primary" /> : <Unlock className="h-3.5 w-3.5 text-muted-foreground" />}
                      </Button>}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {outfit.style_notes && (
          <div className="rounded-xl border-l-2 border-primary/40 bg-muted/45 px-4 py-3 text-sm leading-relaxed text-muted-foreground">
            <span className="font-semibold text-foreground">{t('tip')}</span> {outfit.style_notes}
          </div>
        )}

        {showActions && (
          <div className="mt-auto flex justify-end gap-2 border-t border-border/60 pt-4">
            {onReject && (
              <Button
                variant="ghost"
                size="sm"
                onClick={onReject}
                className="h-8 px-2.5 text-muted-foreground hover:text-destructive"
                aria-label={t('dismissOutfit')}
              >
                <ThumbsDown className="h-4 w-4" />
              </Button>
            )}
            {onAccept && (
              <Button size="sm" onClick={onAccept} className="gap-1.5 text-xs h-8">
                <ThumbsUp className="h-3.5 w-3.5" />
                {t('options.chooseThis')}
              </Button>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function OutfitResultsView({
  outfits,
  occasion,
  temperatureUnit,
  baseItemId,
  onAccept,
  onReject,
  onTryAnother,
  onNewRequest,
  t,
  tContext,
  lockedItemIds,
  onToggleLock,
  onChangeItem,
  activeIndex,
  onActiveIndexChange,
}: {
  outfits: Outfit[];
  occasion: string;
  temperatureUnit: TempUnit;
  baseItemId?: string;
  onAccept: (outfit?: Outfit) => void;
  onReject: (outfit?: Outfit) => void;
  onTryAnother: () => void;
  onNewRequest: () => void;
  t: Translator;
  tContext: Translator;
  lockedItemIds: string[];
  onToggleLock: (itemId: string) => void;
  onChangeItem: (outfit: Outfit, item: OutfitItem) => void;
  activeIndex: number;
  onActiveIndexChange: (index: number) => void;
}) {
  const locale = useLocale();
  const conditionLabel = useWeatherConditionLabel();
  const occasionLabel = useOccasionLabel();
  const currentOutfit = outfits[activeIndex] ?? outfits[0];
  const looksRailRef = useRef<HTMLDivElement>(null);
  const scrollLooks = (dir: 1 | -1) => {
    const rail = looksRailRef.current;
    if (!rail) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    rail.scrollBy({ left: dir * rail.clientWidth * 0.75, behavior: reduced ? 'auto' : 'smooth' });
  };

  return (
    <div className="space-y-6">
      {/* Header with occasion and start over */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Badge variant="secondary" className="text-sm px-3 py-1">
            {occasionLabel(occasion)}
          </Badge>
          <Badge variant="outline" className="text-sm px-3 py-1">
            {t('visualOutfit.lookCount', { count: outfits.length })}
          </Badge>
          {currentOutfit?.scheduled_for && (
            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              <CalendarDays className="h-3 w-3" />
              {formatShortDate(currentOutfit.scheduled_for, locale)}
            </span>
          )}
        </div>
        <Button variant="ghost" size="sm" onClick={onNewRequest}>
          {t('startOver')}
        </Button>
      </div>

      {/* Weather info */}
      {currentOutfit?.weather && (
        <div className="flex items-center gap-4 text-sm text-muted-foreground p-3 rounded-lg bg-muted/50">
          <div className="flex items-center gap-1.5">
            <Thermometer className="h-4 w-4" />
            <span>{formatTemp(currentOutfit.weather.temperature, temperatureUnit)}</span>
            <span className="text-xs opacity-70">{t('weather.feelsLikeInline', { temp: displayValue(currentOutfit.weather.feels_like, temperatureUnit) })}</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Droplets className="h-4 w-4" />
            <span>{t('weather.rainChance', { chance: currentOutfit.weather.precipitation_chance })}</span>
          </div>
          <Badge variant="outline">
            {conditionLabel(currentOutfit.weather.condition)}
          </Badge>
        </div>
      )}

        {/* The single matching outfit — visual results with avatar preview */}
        <VisualOutfitResults
          key={currentOutfit.id}
          outfit={currentOutfit}
          onTryAnother={onTryAnother}
          onAccept={onAccept}
          onReject={onReject}
        />

        {outfits.length > 1 && (
          <section aria-label={t('visualOutfit.moreLooks')} className="space-y-3">
            <div className="flex items-center justify-between gap-4">
              <h3 className="eyebrow">{t('visualOutfit.moreLooks')}</h3>
              <div className="flex gap-2">
                <Button type="button" variant="outline" size="icon" onClick={() => scrollLooks(-1)} aria-label="Previous looks" className="h-9 w-9 rounded-full">
                  <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                </Button>
                <Button type="button" variant="outline" size="icon" onClick={() => scrollLooks(1)} aria-label="Next looks" className="h-9 w-9 rounded-full">
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>
            </div>
            <div
              ref={looksRailRef}
              className="scrollbar-none flex snap-x snap-mandatory gap-4 overflow-x-auto pb-2"
              style={{ touchAction: 'pan-y' }}
            >
              {outfits.map((look, index) => (
                <button
                  key={look.id}
                  type="button"
                  aria-pressed={index === activeIndex}
                  onClick={() => onActiveIndexChange(index)}
                  className={cn(
                    'w-60 shrink-0 snap-start rounded-2xl border bg-card p-3 text-left shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md',
                    index === activeIndex && 'ring-2 ring-primary/70 shadow-md',
                  )}
                >
                  <span className="flex gap-2" aria-hidden="true">
                    {look.items.slice(0, 3).map((item) => (
                      <span key={item.id} className="relative h-16 w-16 shrink-0 overflow-hidden rounded-lg bg-white">
                        {(item.product_photo_url || item.cutout_url || item.thumbnail_url || item.image_url) && (
                          <Image
                            src={(item.product_photo_url || item.cutout_url || item.thumbnail_url || item.image_url)!}
                            alt=""
                            fill
                            className="object-contain p-1.5"
                            sizes="64px"
                          />
                        )}
                      </span>
                    ))}
                  </span>
                  <span className="mt-3 block line-clamp-2 text-sm font-medium leading-snug">
                    {look.reasoning || t('yourOutfit')}
                  </span>
                  <span className="mt-1 block text-xs capitalize text-muted-foreground">
                    {occasionLabel(look.occasion)}
                  </span>
                  {look.highlights?.[0] && (
                    <span className="mt-1 block line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                      {look.highlights[0]}
                    </span>
                  )}
                </button>
              ))}
            </div>
          </section>
        )}
    </div>
  );
}

// Only one look is generated per request; anything replaced along the way is
// skipped so it does not sit in history as pending forever.
async function discardAlternatives(outfits: Outfit[], keepId?: string) {
  await Promise.allSettled(
    outfits
      .filter((o) => o.id !== keepId)
      .map((o) => api.post(`/outfits/${o.id}/skip`))
  );
}

const BASE_ITEM_FILTER_TYPES = [
  'shirt', 't-shirt', 'pants', 'jeans', 'shoes', 'sneakers', 'jacket', 'dress',
] as const satisfies readonly ClothingTypeValue[];

const MOOD_OPTIONS = ['confident', 'relaxed', 'stylish', 'minimal', 'adventurous', 'elegant', 'sporty'] as const;
const DESTINATION_OPTIONS = ['office', 'restaurant', 'cafe', 'outdoor', 'shopping_mall', 'party_venue', 'travel'] as const;
const STYLE_OPTIONS = ['casual', 'streetwear', 'smart_casual', 'formal', 'minimal', 'classic', 'trendy'] as const;
const REVISION_REASONS = ['color', 'fit', 'style', 'occasion', 'comfort'] as const;

function SuggestContent() {
  const typeLabel = useTypeLabel();
  const t = useTranslations('suggest');
  const tCommon = useTranslations('common');
  const tTypes = useTranslations('constants.types');
  const tContext = useTranslations('suggest.stylistContext');
  const tDashboard = useTranslations('dashboard');
  const describeError = useDescribeError();
  const searchParams = useSearchParams();
  const preselectedItemId = searchParams.get('item');
  const { data: preselectedItem } = useItem(preselectedItemId || '');
  const { data: session } = useSession();
  const { data: weather, isLoading: weatherLoading } = useWeather();
  const { data: prefs } = usePreferences();
  // The backend rejects suggestions below 12 valid wardrobe items; mirror that
  // gate here so locked users get an onboarding path instead of an error toast.
  const { data: wardrobeProgress } = useWardrobeProgress();
  const wardrobeLocked = wardrobeProgress != null && !wardrobeProgress.unlocked;
  const temperatureUnit: TempUnit = prefs?.temperature_unit === 'fahrenheit' ? 'fahrenheit' : 'celsius';
  const [selectedOccasion, setSelectedOccasion] = useState<string | null>(null);
  const [occasionInitialized, setOccasionInitialized] = useState(false);
  const [weatherOverride, setWeatherOverride] = useState<WeatherOverride | null>(null);
  const [selectedItem, setSelectedItem] = useState<Item | null>(null);
  const [isItemPickerOpen, setIsItemPickerOpen] = useState(false);
  const [filterType, setFilterType] = useState<string | undefined>(undefined);
  const [isGenerating, setIsGenerating] = useState(false);
  const [outfits, setOutfits] = useState<Outfit[]>([]);
  const [activeOptionIndex, setActiveOptionIndex] = useState<number>(0);
  const [error, setError] = useState<string | null>(null);
  const [mood, setMood] = useState<NonNullable<SuggestRequest['mood']> | ''>('');
  const [destination, setDestination] = useState<NonNullable<SuggestRequest['destination']> | ''>('');
  const [stylePreference, setStylePreference] = useState<NonNullable<SuggestRequest['style_preference']> | ''>('');
  const [destinationDetail, setDestinationDetail] = useState('');
  const [customOccasion, setCustomOccasion] = useState('');
  const [lockedItemIds, setLockedItemIds] = useState<string[]>([]);
  const [swapTarget, setSwapTarget] = useState<OutfitItem | null>(null);
  const [isSwapPickerOpen, setIsSwapPickerOpen] = useState(false);
  const [isRevisionDialogOpen, setIsRevisionDialogOpen] = useState(false);
  const [revisionItemIds, setRevisionItemIds] = useState<string[]>([]);
  const [revisionReason, setRevisionReason] = useState<NonNullable<SuggestRequest['change_feedback']> | ''>('');

  useEffect(() => {
    if (preselectedItem && !selectedItem) {
      setSelectedItem(preselectedItem);
    }
  }, [preselectedItem, selectedItem]);

  useEffect(() => {
    if (prefs?.default_occasion && !occasionInitialized && !selectedOccasion) {
      setSelectedOccasion(prefs.default_occasion);
      setOccasionInitialized(true);
    }
  }, [prefs, occasionInitialized, selectedOccasion]);

  const handleGenerate = async (
    includeOverrides?: string[],
    excludeIds: string[] = [],
    omitBaseItemIds?: string | string[],
    changeFeedback?: SuggestRequest['change_feedback'],
    changeEntireLook = false,
  ) => {
    // Keep this guard here as well as on the primary button because outfit swaps
    // and other result actions can call the same generation handler.
    if (!selectedOccasion || !mood || !destination || !stylePreference) {
      setError(tContext('requiredFieldsError'));
      return;
    }
    applySessionToken(session);

    setIsGenerating(true);
    setError(null);

    try {
      const omittedIds = new Set(Array.isArray(omitBaseItemIds) ? omitBaseItemIds : omitBaseItemIds ? [omitBaseItemIds] : []);
      const request: SuggestRequest = {
        occasion: selectedOccasion,
        include_items: Array.from(new Set([
          ...(selectedItem && !omittedIds.has(selectedItem.id) ? [selectedItem.id] : []),
          ...(includeOverrides ?? lockedItemIds),
        ])),
        ...(excludeIds.length ? { exclude_items: excludeIds } : {}),
        ...(mood ? { mood } : {}),
        ...(destination ? { destination } : {}),
        ...(stylePreference ? { style_preference: stylePreference } : {}),
        ...(destinationDetail.trim() ? { custom_context: destinationDetail.trim() } : {}),
        ...(customOccasion.trim() ? { custom_occasion: customOccasion.trim() } : {}),
        ...(changeFeedback ? { change_feedback: changeFeedback } : {}),
        ...(changeEntireLook ? { change_entire_look: true } : {}),
      };

      if (weatherOverride) {
        request.weather_override = {
          temperature: weatherOverride.temperature,
          feels_like: weatherOverride.temperature,
          humidity: 50,
          precipitation_chance: weatherOverride.condition === 'rainy' ? 80 : weatherOverride.condition === 'cloudy' ? 30 : 10,
          condition: weatherOverride.condition,
        };
      }

      const result = await api.post<Outfit[]>('/outfits/suggest-options', request);
      // Three suggestions by default; tabs switch between them.
      const single = result;
      setOutfits(single);
      setActiveOptionIndex(0);
      return single;
    } catch (err) {
      setError(describeError(err, t('error')));
      console.error('Suggestion error:', err);
      return [];
    } finally {
      setIsGenerating(false);
    }
  };

  const handleAccept = async (targetOutfit?: Outfit) => {
    const outfitToAccept = targetOutfit || outfits[activeOptionIndex];
    if (!outfitToAccept) return;

    applySessionToken(session);

    try {
      await api.post(`/outfits/${outfitToAccept.id}/accept`);
      // Every look was already persisted, so the ones left over are marked skipped rather
      // than rejected: rejecting would auto-exclude their items from today's suggestions,
      // and those items mostly overlap with the outfit just accepted.
      await discardAlternatives(outfits, outfitToAccept.id);
      setOutfits([]);
      setSelectedOccasion(null);
    } catch (err) {
      console.error('Accept error:', err);
    }
  };

  const handleTryAnother = () => {
    const currentOutfit = outfits[activeOptionIndex];
    if (!currentOutfit) return;
    setRevisionItemIds([]);
    setRevisionReason('');
    setIsRevisionDialogOpen(true);
  };

  const handleReviseOutfit = async () => {
    const currentOutfit = outfits[activeOptionIndex];
    if (!currentOutfit || revisionItemIds.length === 0 || !revisionReason) return;

    const changingEverything = revisionItemIds.length === currentOutfit.items.length;

    const keepIds = currentOutfit.items
      .filter((item) => !revisionItemIds.includes(item.id))
      .map((item) => item.id);
    const includeIds = changingEverything ? [] : Array.from(new Set([
      ...keepIds,
      ...lockedItemIds.filter((id) => !revisionItemIds.includes(id)),
    ]));
    const excludeIds = changingEverything
      ? Array.from(new Set([...revisionItemIds, ...(selectedItem ? [selectedItem.id] : [])]))
      : revisionItemIds;
    const previousOutfits = [...outfits];
    setIsRevisionDialogOpen(false);
    const nextOutfits = await handleGenerate(
      includeIds,
      excludeIds,
      changingEverything ? selectedItem?.id : revisionItemIds,
      revisionReason,
      changingEverything,
    );
    if (nextOutfits?.length) {
      setLockedItemIds(includeIds);
      await discardAlternatives(previousOutfits);
    }
  };

  const handleToggleLock = (itemId: string) => {
    setLockedItemIds((current) => current.includes(itemId)
      ? current.filter((id) => id !== itemId)
      : [...current, itemId]);
  };

  const handleChangePiece = async (replacement: Item) => {
    if (!swapTarget) return;
    if (replacement.id === swapTarget.id) {
      setIsSwapPickerOpen(false);
      setSwapTarget(null);
      return;
    }
    const currentOutfit = outfits[activeOptionIndex];
    if (!currentOutfit) return;
    const keptIds = currentOutfit.items.filter((item) => item.id !== swapTarget.id).map((item) => item.id);
    const includeIds = Array.from(new Set([...keptIds, replacement.id]));
    const previousOutfits = [...outfits];
    setIsSwapPickerOpen(false);
    setSwapTarget(null);
    const nextOutfits = await handleGenerate(includeIds, [swapTarget.id], swapTarget.id);
    if (nextOutfits?.length) {
      setLockedItemIds(includeIds);
      await discardAlternatives(previousOutfits);
    }
  };

  const handleReject = async (targetOutfit?: Outfit) => {
    const outfitToReject = targetOutfit || outfits[activeOptionIndex];
    if (!outfitToReject) return;

    applySessionToken(session);

    try {
      await api.post(`/outfits/${outfitToReject.id}/reject`);
    } catch (err) {
      console.error('Reject error:', err);
    }

    const remaining = outfits.filter((o) => o.id !== outfitToReject.id);
    if (remaining.length > 0) {
      setOutfits(remaining);
      setActiveOptionIndex((prev) => Math.min(prev, remaining.length - 1));
    } else {
      setOutfits([]);
      handleGenerate();
    }
  };

  const handleNewRequest = async () => {
    await discardAlternatives(outfits);
    setOutfits([]);
    setActiveOptionIndex(0);
    setSelectedOccasion(null);
    setLockedItemIds([]);
    setError(null);
  };

  return (
    <div
      className={cn(
        "mx-auto space-y-7 pb-8 transition-all duration-300",
        "max-w-6xl"
      )}
    >
      <AdProcessingController placement="outfitGeneration" active={isGenerating} />
      <div className="relative overflow-hidden rounded-[2rem] border border-border/50 bg-[linear-gradient(118deg,hsl(var(--card))_0%,hsl(var(--muted)/.55)_100%)] px-6 py-7 sm:px-9 sm:py-9">
        <div className="pointer-events-none absolute -right-14 -top-24 h-72 w-72 rounded-full bg-primary/10 blur-3xl" />
        <div className="relative max-w-3xl space-y-3">
          <p className="eyebrow flex items-center gap-2"><Sparkles className="h-3.5 w-3.5 text-primary" />{t('yourOutfit')}</p>
          <h1 className="page-title">{t(getGreetingKey())}</h1>
          <p className="max-w-xl text-sm leading-relaxed text-muted-foreground sm:text-base">{t('subtitle')}</p>
        </div>
      </div>

      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      {wardrobeLocked && wardrobeProgress ? (
        <Card className="overflow-hidden rounded-[1.75rem] border-border/50 shadow-sm">
          <CardContent className="space-y-5 p-6 text-center sm:p-10">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-muted">
              <Lock className="h-6 w-6 text-muted-foreground" aria-hidden="true" />
            </div>
            <div className="space-y-2">
              <h2 className="font-serif text-xl font-medium tracking-tight sm:text-2xl">
                {tDashboard('wardrobeProgress.title')}
              </h2>
              <p className="text-sm text-muted-foreground">
                {tDashboard('wardrobeProgress.almostThere')}
              </p>
            </div>
            <div className="mx-auto max-w-sm space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">
                  {tDashboard('wardrobeProgress.itemsAdded', {
                    count: wardrobeProgress.valid_count,
                    required: wardrobeProgress.required,
                  })}
                </span>
                <span className="font-medium">
                  {Math.min(100, Math.round((wardrobeProgress.valid_count / wardrobeProgress.required) * 100))}%
                </span>
              </div>
              <div
                className="h-2 overflow-hidden rounded-full bg-muted"
                role="progressbar"
                aria-valuenow={wardrobeProgress.valid_count}
                aria-valuemin={0}
                aria-valuemax={wardrobeProgress.required}
              >
                <div
                  className="h-full rounded-full bg-primary transition-all duration-500"
                  style={{ width: `${Math.min(100, (wardrobeProgress.valid_count / wardrobeProgress.required) * 100)}%` }}
                />
              </div>
              <p className="text-xs text-muted-foreground">
                {tDashboard('wardrobeProgress.remaining', { count: wardrobeProgress.remaining })}
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2">
              <Button asChild className="gap-1.5">
                <Link href="/dashboard/wardrobe">
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  {tDashboard('wardrobeProgress.addClothes')}
                </Link>
              </Button>
              <Button asChild variant="outline" className="gap-1.5">
                <Link href="/dashboard/scan">{tDashboard('wardrobeProgress.scanOutfit')}</Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : outfits.length === 0 ? (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.35fr)_minmax(300px,.65fr)] xl:items-start">
          {/* Weather context */}
          <div className="xl:order-2 xl:sticky xl:top-6">
            <WeatherCard weather={weather} isLoading={weatherLoading} temperatureUnit={temperatureUnit} t={t} />
          </div>

          {/* Main selection card */}
          <Card className="overflow-hidden rounded-[1.75rem] border-border/50 shadow-sm xl:order-1">
            <CardContent className="space-y-7 p-5 sm:p-8">
              {/* Occasion selection */}
              <div className="space-y-3">
                <h2 className="font-serif text-xl font-medium tracking-tight sm:text-2xl">
                  {t('occasionPrompt')} <span aria-hidden="true" className="text-primary">*</span>
                </h2>
                <OccasionChips
                  selected={selectedOccasion}
                  onSelect={setSelectedOccasion}
                  extraOccasions={[prefs?.default_occasion]}
                />
              </div>

              <div className="grid gap-3 border-t border-border/60 pt-6 sm:grid-cols-3">
                <div className="space-y-2">
                  <label className="text-xs font-medium uppercase tracking-[.12em] text-muted-foreground">{tContext('mood')} <span aria-hidden="true" className="text-primary">*</span></label>
                  <Select value={mood} onValueChange={(value) => setMood(value as NonNullable<SuggestRequest['mood']>)}>
                    <SelectTrigger className="h-11 rounded-xl border-border/60 bg-background" aria-required="true"><SelectValue placeholder="Choose..." /></SelectTrigger>
                    <SelectContent>
                      {MOOD_OPTIONS.map((value) => <SelectItem key={value} value={value}>{tContext(`moods.${value}`)}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <label className="text-xs font-medium uppercase tracking-[.12em] text-muted-foreground">{tContext('destination')} <span aria-hidden="true" className="text-primary">*</span></label>
                  <Select value={destination} onValueChange={(value) => setDestination(value as NonNullable<SuggestRequest['destination']>)}>
                    <SelectTrigger className="h-11 rounded-xl border-border/60 bg-background" aria-required="true"><SelectValue placeholder="Choose..." /></SelectTrigger>
                    <SelectContent>
                      {DESTINATION_OPTIONS.map((value) => <SelectItem key={value} value={value}>{tContext(`destinations.${value}`)}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <label className="text-xs font-medium uppercase tracking-[.12em] text-muted-foreground">{tContext('style')} <span aria-hidden="true" className="text-primary">*</span></label>
                  <Select value={stylePreference} onValueChange={(value) => setStylePreference(value as NonNullable<SuggestRequest['style_preference']>)}>
                    <SelectTrigger className="h-11 rounded-xl border-border/60 bg-background" aria-required="true"><SelectValue placeholder="Choose..." /></SelectTrigger>
                    <SelectContent>
                      {STYLE_OPTIONS.map((value) => <SelectItem key={value} value={value}>{tContext(`styleOptions.${value}`)}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </div>
                <Input
                  value={customOccasion}
                  onChange={(event) => setCustomOccasion(event.target.value.slice(0, 60))}
                  placeholder={tContext('customOccasion')}
                  maxLength={60}
                  className="h-11 rounded-xl border-border/60 sm:col-span-3"
                  aria-label={tContext('customOccasion')}
                />
                {destination && (
                  <Input
                    value={destinationDetail}
                    onChange={(event) => setDestinationDetail(event.target.value.slice(0, 80))}
                    placeholder={tContext('destinationDetail')}
                    maxLength={80}
                    className="h-11 rounded-xl border-border/60 sm:col-span-3"
                    aria-label={tContext('destinationDetail')}
                  />
                )}
                {(mood || destination || stylePreference || customOccasion || destinationDetail) && (
                  <button type="button" onClick={() => { setMood(''); setDestination(''); setStylePreference(''); setCustomOccasion(''); setDestinationDetail(''); }} className="justify-self-start text-xs text-muted-foreground underline-offset-4 hover:text-foreground hover:underline sm:col-span-3">{tContext('reset')}</button>
                )}
              </div>

              {/* Base item selection */}
              <div className="space-y-3 pt-1 border-t">
                <div className="space-y-0.5">
                  <h2 className="font-semibold text-sm sm:text-base flex items-center gap-2">
                    <Sparkles className="h-4 w-4 text-primary" />
                    {t('baseItem.title')}
                  </h2>
                  <p className="text-xs text-muted-foreground">
                    {t('baseItem.subtitle')}
                  </p>
                </div>

                {!selectedItem ? (
                  <Button
                    type="button"
                    variant="outline"
                    className="w-full h-16 border-dashed border-2 flex items-center justify-center gap-3 hover:border-primary/60 hover:bg-primary/5 transition-all text-muted-foreground hover:text-foreground"
                    onClick={() => setIsItemPickerOpen(true)}
                  >
                    <div className="p-2 rounded-full bg-muted">
                      <Plus className="h-4 w-4" />
                    </div>
                    <div className="text-left">
                      <span className="text-sm font-medium block text-foreground">
                        {t('baseItem.chooseItem')}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {t('baseItem.chooseItemHint')}
                      </span>
                    </div>
                  </Button>
                ) : (
                  <div className="flex items-center justify-between p-3 rounded-xl border bg-card/80 shadow-sm gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="relative w-14 h-14 rounded-lg overflow-hidden border bg-muted flex-shrink-0">
                        {selectedItem.thumbnail_url || selectedItem.image_url ? (
                          <Image
                            src={(selectedItem.thumbnail_url || selectedItem.image_url)!}
                            alt={selectedItem.name || typeLabel(selectedItem.type)}
                            fill
                            className="object-cover"
                            sizes="56px"
                          />
                        ) : (
                          <div className="w-full h-full flex items-center justify-center bg-muted">
                            <Shirt className="h-6 w-6 text-muted-foreground" />
                          </div>
                        )}
                      </div>
                      <div className="min-w-0 space-y-1">
                        <div className="flex items-center gap-2">
                          <Badge variant="default" className="text-[10px] px-1.5 py-0">
                            {t('baseItem.mustInclude')}
                          </Badge>
                          <Badge variant="secondary" className="text-[10px] capitalize px-1.5 py-0">
                            {typeLabel(selectedItem.type)}
                          </Badge>
                        </div>
                        <p className="text-sm font-medium truncate">
                          {selectedItem.name || typeLabel(selectedItem.type)}
                        </p>
                        {selectedItem.primary_color && (
                          <p className="text-xs text-muted-foreground capitalize truncate">
                            {selectedItem.primary_color}
                          </p>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-1 flex-shrink-0">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => setIsItemPickerOpen(true)}
                        className="text-xs"
                      >
                        {t('baseItem.change')}
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        onClick={() => setSelectedItem(null)}
                        className="h-8 w-8 text-muted-foreground hover:text-destructive"
                        title={t('baseItem.remove')}
                        aria-label={t('baseItem.remove')}
                      >
                        <X className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                )}
              </div>

              {/* Weather override (collapsible) */}
              <WeatherOverrideSection
                weather={weatherOverride}
                onChange={setWeatherOverride}
                temperatureUnit={temperatureUnit}
                t={t}
              />

              {/* Generate button */}
              <div className="pt-2">
                <Button
                  size="lg"
                  className="w-full gap-2"
                  onClick={() => handleGenerate()}
                  disabled={isGenerating || !selectedOccasion || !mood || !destination || !stylePreference}
                >
                  {isGenerating ? (
                    <>
                      <Loader2 className="h-5 w-5 animate-spin" />
                      {t('generating')}
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-5 w-5" />
                      {t('getSuggestion')}
                    </>
                  )}
                </Button>
              </div>

              {isGenerating && (
                <div className="mt-6 flex gap-4 overflow-hidden" aria-hidden="true">
                  {[0, 1, 2].map((i) => (
                    <div key={i} className="w-56 shrink-0">
                      <div className="aspect-[4/5] animate-pulse rounded-2xl bg-muted" />
                      <div className="mt-3 h-3 w-3/4 animate-pulse rounded bg-muted" />
                      <div className="mt-2 h-3 w-1/2 animate-pulse rounded bg-muted" />
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      ) : (
        <OutfitResultsView
          outfits={outfits}
          occasion={customOccasion.trim() || selectedOccasion || prefs?.default_occasion || 'casual'}
          temperatureUnit={temperatureUnit}
          baseItemId={selectedItem?.id}
          onAccept={handleAccept}
          onReject={handleReject}
          onTryAnother={handleTryAnother}
          onNewRequest={handleNewRequest}
          tContext={tContext}
          lockedItemIds={lockedItemIds}
          onToggleLock={handleToggleLock}
          onChangeItem={(outfit, item) => {
            setActiveOptionIndex(Math.max(0, outfits.findIndex((candidate) => candidate.id === outfit.id)));
            setSwapTarget(item);
            setFilterType(item.type);
            setIsSwapPickerOpen(true);
          }}
          activeIndex={activeOptionIndex}
          onActiveIndexChange={setActiveOptionIndex}
          t={t}
        />
      )}

      <Dialog open={isRevisionDialogOpen} onOpenChange={setIsRevisionDialogOpen}>
        <DialogContent className="rounded-[1.5rem] p-5 sm:max-w-lg sm:p-6">
          <DialogHeader>
            <DialogTitle className="font-serif text-2xl">{tContext('revisionTitle')}</DialogTitle>
            <DialogDescription>{tContext('revisionDescription')}</DialogDescription>
          </DialogHeader>
          <div className="space-y-5">
            <fieldset className="space-y-2">
              <div className="flex items-center justify-between gap-3">
                <legend className="text-xs font-medium uppercase tracking-[.12em] text-muted-foreground">{tContext('pieceToChange')}</legend>
                <button
                  type="button"
                  className="text-xs font-medium text-primary underline-offset-4 hover:underline"
                  onClick={() => {
                    const allIds = (outfits[activeOptionIndex]?.items ?? []).map((item) => item.id);
                    setRevisionItemIds(revisionItemIds.length === allIds.length ? [] : allIds);
                  }}
                >
                  {revisionItemIds.length === (outfits[activeOptionIndex]?.items.length ?? 0) ? tContext('clearSelection') : tContext('changeEverything')}
                </button>
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                {(outfits[activeOptionIndex]?.items ?? []).map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    aria-pressed={revisionItemIds.includes(item.id)}
                    onClick={() => setRevisionItemIds((current) => current.includes(item.id)
                      ? current.filter((id) => id !== item.id)
                      : [...current, item.id])}
                    className={cn(
                      'rounded-xl border px-3 py-2.5 text-left text-sm transition-colors',
                      revisionItemIds.includes(item.id) ? 'border-primary bg-primary/5 text-foreground' : 'border-border/60 hover:bg-muted/50',
                    )}
                  >
                    <span className="block font-medium">{item.name || typeLabel(item.type)}</span>
                    {item.primary_color && <span className="mt-0.5 block text-xs capitalize text-muted-foreground">{item.primary_color}</span>}
                  </button>
                ))}
              </div>
            </fieldset>
            <fieldset className="space-y-2">
              <legend className="text-xs font-medium uppercase tracking-[.12em] text-muted-foreground">{tContext('dislikePrompt')}</legend>
              <div className="flex flex-wrap gap-2">
                {REVISION_REASONS.map((reason) => (
                  <button
                    key={reason}
                    type="button"
                    aria-pressed={revisionReason === reason}
                    onClick={() => setRevisionReason(reason)}
                    className={cn(
                      'rounded-full border px-3 py-1.5 text-sm transition-colors',
                      revisionReason === reason ? 'border-primary bg-primary text-primary-foreground' : 'border-border/60 hover:bg-muted/50',
                    )}
                  >
                    {tContext(`revisionReasons.${reason}`)}
                  </button>
                ))}
              </div>
            </fieldset>
          </div>
          <div className="flex justify-end gap-2 border-t border-border/50 pt-3">
            <Button variant="outline" className="rounded-full" onClick={() => setIsRevisionDialogOpen(false)}>{tCommon('cancel')}</Button>
            <Button className="rounded-full" onClick={handleReviseOutfit} disabled={!revisionItemIds.length || !revisionReason || isGenerating}>
              <RefreshCw className="mr-2 h-4 w-4" />{tContext('changeOnlyPiece')}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Item Picker Dialog */}
      <Dialog open={isSwapPickerOpen} onOpenChange={setIsSwapPickerOpen}>
        <DialogContent className="flex max-h-[85vh] flex-col rounded-[1.5rem] p-5 sm:max-w-2xl sm:p-6">
          <DialogHeader>
            <DialogTitle className="font-serif text-2xl">{t('baseItem.change')}</DialogTitle>
            <DialogDescription>{tContext('replaceDescription', { item: swapTarget?.name || (swapTarget ? typeLabel(swapTarget.type) : '') })}</DialogDescription>
          </DialogHeader>
          <div className="min-h-0 flex-1 overflow-hidden">
            <ItemPicker
              key={`replace-${filterType ?? 'all'}`}
              selectedIds={new Set(swapTarget ? [swapTarget.id] : [])}
              filterType={filterType}
              onToggle={handleChangePiece}
              hideNeedsWash
              heightClass="h-[52vh]"
            />
          </div>
          <div className="flex justify-end border-t border-border/50 pt-3">
            <Button variant="outline" className="rounded-full" onClick={() => setIsSwapPickerOpen(false)}>{tCommon('cancel')}</Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Item Picker Dialog */}
      <Dialog open={isItemPickerOpen} onOpenChange={setIsItemPickerOpen}>
        <DialogContent className="sm:max-w-xl max-h-[85vh] flex flex-col p-6">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-primary" />
              {t('baseItem.dialogTitle')}
            </DialogTitle>
            <DialogDescription>
              {t('baseItem.dialogDescription')}
            </DialogDescription>
          </DialogHeader>

          {/* Quick Category Filter Chips */}
          <div className="flex gap-1.5 overflow-x-auto py-1 scrollbar-none">
            {[
              { label: t('baseItem.all'), value: undefined },
              ...BASE_ITEM_FILTER_TYPES.map((value) => ({ label: tTypes(value), value })),
            ].map((cat) => (
              <Button
                key={cat.value ?? 'all'}
                type="button"
                variant={filterType === cat.value ? 'default' : 'outline'}
                size="sm"
                className="text-xs h-7 px-2.5 rounded-full flex-shrink-0"
                onClick={() => setFilterType(cat.value)}
              >
                {cat.label}
              </Button>
            ))}
          </div>

          <div className="flex-1 overflow-hidden min-h-0 pt-1">
            <ItemPicker
              key={filterType ?? 'all'}
              selectedIds={selectedItem ? new Set([selectedItem.id]) : new Set()}
              onToggle={(item) => {
                if (selectedItem?.id === item.id) {
                  setSelectedItem(null);
                } else {
                  setSelectedItem(item);
                  setIsItemPickerOpen(false);
                }
              }}
              filterType={filterType}
              hideNeedsWash={true}
              heightClass="h-[340px]"
            />
          </div>

          <div className="flex justify-between items-center pt-3 border-t mt-2">
            {selectedItem ? (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setSelectedItem(null)}
                className="text-xs text-muted-foreground hover:text-destructive"
              >
                {t('baseItem.clear')}
              </Button>
            ) : <div />}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setIsItemPickerOpen(false)}
            >
              {tCommon('done')}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

export default function SuggestPage() {
  return (
    <Suspense
      fallback={
        <div className="max-w-2xl mx-auto space-y-6">
          <div className="space-y-2 text-center">
            <Skeleton className="h-8 w-48 mx-auto" />
            <Skeleton className="h-4 w-64 mx-auto" />
          </div>
          <Card>
            <CardContent className="p-6 space-y-4">
              <Skeleton className="h-24 w-full rounded-lg" />
              <Skeleton className="h-10 w-full" />
            </CardContent>
          </Card>
        </div>
      }
    >
      <SuggestContent />
    </Suspense>
  );
}
