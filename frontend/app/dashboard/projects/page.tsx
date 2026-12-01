import { redirect } from "next/navigation";
import { getSession } from "@/lib/session";
import ProjectsPage from "./_components/ProjectsPage";

export default async function Projects() {
  const session = await getSession();
  if (!session) {
    redirect("/login");
  }
  return <ProjectsPage />;
}
