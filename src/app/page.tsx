import Image from "next/image";

export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-white p-6">
      <div className="flex w-full justify-center overflow-hidden rounded-md md:blur-xs md:hover:blur-none transition-all duration-1000">
        <Image
          src="/hero.jpeg"
          alt="A rice cooker"
          width={1200}
          height={800}
          priority
          className="w-3xl max-w-none shrink-0 rounded-md"
        />
      </div>
      <footer className="w-full max-w-3xl text-sm leading-6 text-neutral-500">
        <p className="text-neutral-900">Ricecooker, LLC</p>
        <p>Makes Collar, a lifting app for iPhone.</p>
        <p>
          <a className="underline-offset-2 hover:underline" href="mailto:hi@ricecooker.io">
            hi@ricecooker.io
          </a>
        </p>
      </footer>
    </main>
  );
}
