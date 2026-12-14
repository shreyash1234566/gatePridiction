import { useState, useEffect, useCallback } from 'react';

export const ROADMAP_START_DATE = '2026-12-14';
export const ROADMAP_EXAM_DATE = '2027-02-07';
export const TOTAL_STUDY_DAYS = 55; // Dec 14, 2026 through Feb 6, 2027

const STORAGE_KEYS = {
  day: 'gate2027_v4_current_day',
  streak: 'gate2027_v4_streak',
  lastDate: 'gate2027_v4_last_date',
  masteredMts: 'gate2027_v4_mastered_mts',
  milestones: 'gate2027_v4_milestones',
};

export function getDateForStudyDay(day: number): string {
  const [y, m, d] = ROADMAP_START_DATE.split('-').map(Number);
  const dt = new Date(y, m - 1, d + (Math.max(1, day) - 1));
  return dt.toLocaleDateString('en-US', {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export function useAdaptiveSchedule(totalPhases: number = 6, _daysPerPhase: number = 10) {
  const [currentDay, setCurrentDayState] = useState<number>(1);
  const [streak, setStreak] = useState<number>(0);
  const [lastStudyDate, setLastStudyDate] = useState<string | null>(null);
  const [lowEnergyMode, setLowEnergyMode] = useState<boolean>(false);
  const [masteredMtIds, setMasteredMtIds] = useState<Set<string>>(new Set());

  useEffect(() => {
    try {
      const savedDay = localStorage.getItem(STORAGE_KEYS.day);
      if (savedDay) {
        const parsed = parseInt(savedDay, 10);
        if (parsed >= 1 && parsed <= TOTAL_STUDY_DAYS) {
          setCurrentDayState(parsed);
        }
      }
      const savedStreak = localStorage.getItem(STORAGE_KEYS.streak);
      if (savedStreak) setStreak(parseInt(savedStreak, 10) || 0);

      const savedDate = localStorage.getItem(STORAGE_KEYS.lastDate);
      if (savedDate) setLastStudyDate(savedDate);

      const savedMts = localStorage.getItem(STORAGE_KEYS.masteredMts);
      if (savedMts) {
        const parsed = JSON.parse(savedMts);
        if (Array.isArray(parsed)) {
          setMasteredMtIds(new Set(parsed));
        }
      }
    } catch (e) {
      console.error('Failed to load v4 schedule state:', e);
    }
  }, []);

  const todayStr = new Date().toISOString().split('T')[0];

  const setCurrentDay = useCallback((day: number) => {
    const clamped = Math.max(1, Math.min(TOTAL_STUDY_DAYS, day));
    setCurrentDayState(clamped);
    localStorage.setItem(STORAGE_KEYS.day, clamped.toString());
  }, []);

  const resetToDayOne = useCallback(() => {
    setCurrentDay(1);
  }, [setCurrentDay]);

  const toggleMasteredMt = useCallback((mtKey: string) => {
    setMasteredMtIds((prev) => {
      const next = new Set(prev);
      if (next.has(mtKey)) {
        next.delete(mtKey);
      } else {
        next.add(mtKey);
      }
      localStorage.setItem(STORAGE_KEYS.masteredMts, JSON.stringify([...next]));
      return next;
    });
  }, []);

  const markDayMicroTopics = useCallback((mtKeys: string[], mastered: boolean) => {
    setMasteredMtIds((prev) => {
      const next = new Set(prev);
      mtKeys.forEach((k) => {
        if (mastered) next.add(k);
        else next.delete(k);
      });
      localStorage.setItem(STORAGE_KEYS.masteredMts, JSON.stringify([...next]));
      return next;
    });
  }, []);

  const getPhaseForDay = (day: number): number => {
    if (day <= 10) return 1;
    if (day <= 22) return 2;
    if (day <= 32) return 3;
    if (day <= 42) return 4;
    if (day <= 50) return 5;
    return Math.min(totalPhases, 6);
  };

  const completeDay = useCallback(() => {
    if (lastStudyDate !== todayStr) {
      const yesterday = new Date();
      yesterday.setDate(yesterday.getDate() - 1);
      const yesterdayStr = yesterday.toISOString().split('T')[0];
      const nextStreak = lastStudyDate === yesterdayStr ? streak + 1 : 1;
      setStreak(nextStreak);
      localStorage.setItem(STORAGE_KEYS.streak, nextStreak.toString());
    }

    setLastStudyDate(todayStr);
    localStorage.setItem(STORAGE_KEYS.lastDate, todayStr);

    if (!lowEnergyMode && currentDay < TOTAL_STUDY_DAYS) {
      const nextDay = currentDay + 1;
      setCurrentDay(nextDay);
    }

    setLowEnergyMode(false);
  }, [currentDay, lastStudyDate, lowEnergyMode, setCurrentDay, streak, todayStr]);

  const toggleLowEnergyMode = useCallback(() => {
    setLowEnergyMode((prev) => !prev);
  }, []);

  const currentPhaseNum = getPhaseForDay(currentDay);

  return {
    currentDay,
    setCurrentDay,
    resetToDayOne,
    currentDayIndex: (currentDay - 1) % 10,
    currentPhase: currentPhaseNum.toString(),
    streak,
    lastStudyDate,
    lowEnergyMode,
    toggleLowEnergyMode,
    completeDay,
    todayStr,
    masteredMtIds,
    toggleMasteredMt,
    markDayMicroTopics,
  };
}
