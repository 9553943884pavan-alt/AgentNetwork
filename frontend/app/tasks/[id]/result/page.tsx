import { Mission } from "@/components/tasks";
export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <Mission key={id} id={id} result />;
}
