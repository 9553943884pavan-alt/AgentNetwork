import Registration from "@/components/registration";
export default async function Page({ searchParams }: { searchParams: Promise<{ id?: string }> }) {
  const { id } = await searchParams;
  const agent = typeof id === "string" ? id : "";
  return <Registration key={agent} agent={agent} />;
}
