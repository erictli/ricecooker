import { DESCRIPTION, EMAIL, ERIC, ERIC_BIO, ERIC_PROFILES, NAME, PRODUCTS, SERVICES, SITE } from "../site";

// The site in plain Markdown for language models and agents (llmstxt.org), made at build time from the same words as
// the page.
export const dynamic = "force-static";

export function GET() {
  const products = PRODUCTS.map((p) => {
    const name = p.status ? `${p.name} (${p.status})` : p.name;
    return `- ${p.href ? `[${name}](${new URL(p.href, SITE)})` : name}: ${p.about}`;
  });
  const text = [
    `# ${NAME}`,
    "",
    `> ${DESCRIPTION}`,
    "",
    "## What we make",
    "",
    ...products,
    "",
    "## Work with us",
    "",
    `${SERVICES} To start a project, email ${EMAIL}.`,
    "",
    "## About Eric Li",
    "",
    `${ERIC_BIO} More about him, his projects and his writing: ${ERIC}/llms.txt`,
    "",
    `- Website: ${ERIC}`,
    ...ERIC_PROFILES.map((p) => `- ${p.name}: ${p.href}`),
    "",
    "## Contact",
    "",
    `- Email: ${EMAIL}`,
    "",
  ].join("\n");
  return new Response(text, { headers: { "Content-Type": "text/markdown; charset=utf-8" } });
}
