// theme ke hisaab se screenshot: light ya dark
export default function Pic({ name, alt = "", className = "" }: { name: string; alt?: string; className?: string }) {
  return (
    <>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`/film/${name}-light.jpg`} alt={alt} className={`${className} dark:hidden`} />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`/film/${name}.jpg`} alt={alt} className={`${className} hidden dark:block`} />
    </>
  );
}
