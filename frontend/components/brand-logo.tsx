import Image from 'next/image';

type BrandLogoProps = {
  alt?: string;
  className: string;
};

export function BrandLogo({ alt = '', className }: BrandLogoProps) {
  return (
    <>
      <Image
        src="/wearmix-logo-light.svg"
        alt={alt}
        width={860}
        height={230}
        className={`${className} dark:hidden`}
      />
      <Image
        src="/wearmix-logo-dark.svg"
        alt={alt}
        width={860}
        height={230}
        className={`${className} hidden dark:block`}
      />
    </>
  );
}
