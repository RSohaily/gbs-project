import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./api";

export const useMeta = () =>
  useQuery({
    queryKey: ["meta"],
    queryFn: () => api.get("/meta").then((r) => r.data),
    refetchInterval: (q) => (q.state.data?.ready ? false : 3000),
  });

export const useContextLayers = () =>
  useQuery({ queryKey: ["context"], queryFn: () => api.get("/context").then((r) => r.data), staleTime: Infinity });

export const useListings = (version) =>
  useQuery({
    queryKey: ["listings", version],
    queryFn: () => api.get("/listings").then((r) => r.data),
    enabled: !!version,
  });

export const useRefreshAll = () => {
  const qc = useQueryClient();
  return () => qc.invalidateQueries();
};
