"use client";

// One review, on one page: Admin directs it; a person asked fills in their part.
import { useParams } from "next/navigation";
import ReviewCasePage from "@/components/reviews/ReviewCasePage";

export default function ReviewCaseRoute() {
  const params = useParams<{ id: string }>();
  return <ReviewCasePage caseId={params.id} />;
}
