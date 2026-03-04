import Image from "next/image";

export default function Home() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-white p-6">
      <div className="flex w-full justify-center overflow-hidden rounded-md md:blur-xs md:hover:blur-none transition-all duration-1000">
        <Image
          src="/hero.jpeg"
          alt="Hero image"
          width={1200}
          height={800}
          priority
          className="w-3xl max-w-none shrink-0 rounded-md"
        />
      </div>
    </div>
  );
}
