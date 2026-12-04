"use client";

// One company review cycle: scope and launch before it starts; progress, pause / stop / close and the decision board after.
import { useParams } from "next/navigation";
import CyclePage from "@/components/reviews/CyclePage";

export default function ReviewCycleRoute() {
  const params = useParams<{ id: string }>();
  return <CyclePage cycleId={params.id} />;
}
