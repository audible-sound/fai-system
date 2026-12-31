import { Suspense } from "react";
import VideoPage from "../../VideoPage";

export default function Page({ params }: PageProps<"/videos/[id]">) {
  return (
    <Suspense>
      {params.then(({ id }) => (
        <VideoPage key={id} id={Number(id)} />
      ))}
    </Suspense>
  );
}
