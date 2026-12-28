import { Directory } from "@/components/market";
export default async function Page({ searchParams }: { searchParams: Promise<{ skill?: string }> }) {
  const { skill } = await searchParams;
  const initial = typeof skill === "string" ? skill : "";
  return <Directory key={initial} initial={initial} />;
}
