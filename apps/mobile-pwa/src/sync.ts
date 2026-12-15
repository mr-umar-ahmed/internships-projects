export interface OfflineVitalEntry {
  id: string;
  patientId: string;
  systolicBpMmhg: number;
  glucoseMgDl: number;
  recordedAtIso: string;
}

export function parseVoiceVitalsTranscript(transcript: string): {
  systolicBpMmhg: number | null;
  glucoseMgDl: number | null;
} {
  const nums = transcript.match(/\d+(?:\.\d+)?/g)?.map(Number) ?? [];
  const sbp = nums[0] !== undefined && nums[0] >= 50 && nums[0] <= 280 ? nums[0] : null;
  const glu = nums[1] !== undefined && nums[1] >= 20 && nums[1] <= 800 ? nums[1] : null;
  return { systolicBpMmhg: sbp, glucoseMgDl: glu };
}

export async function syncQueuedVitals(
  queue: OfflineVitalEntry[],
  postFn: (entry: OfflineVitalEntry) => Promise<boolean>
): Promise<{ syncedIds: string[]; remaining: OfflineVitalEntry[] }> {
  const syncedIds: string[] = [];
  const remaining: OfflineVitalEntry[] = [];
  for (const item of queue) {
    try {
      const ok = await postFn(item);
      if (ok) {
        syncedIds.push(item.id);
      } else {
        remaining.push(item);
      }
    } catch {
      remaining.push(item);
    }
  }
  return { syncedIds, remaining };
}
