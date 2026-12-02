// Placeholder data so the dashboard has something to show until the backend
// serves a student's interview history. All of it is made up.
// TODO: replace with real history once the backend has an endpoint for it.

export const MAX_SCORE = 4;

export const rubricAreas = [
  { id: "relevance", label: "Relevance", long: "Relevance" },
  { id: "completeness", label: "Completeness", long: "Completeness" },
  { id: "structure", label: "Structure", long: "Structure (STAR)" },
  { id: "specificity", label: "Specificity", long: "Specificity" },
  { id: "communication", label: "Communication", long: "Communication" },
] as const;

export type AreaId = (typeof rubricAreas)[number]["id"];

export type PastInterview = {
  id: string;
  title: string;
  date: string;
  questions: number;
  scores: Record<AreaId, number>;
  glow: string;
  grow: string;
  quote: string;
};

// Newest first.
export const sampleInterviews: PastInterview[] = [
  {
    id: "sample-3",
    title: "Mock interview 3",
    date: "Nov 28",
    questions: 5,
    scores: {
      relevance: 3.9,
      completeness: 3.3,
      structure: 2.8,
      specificity: 3.5,
      communication: 3.6,
    },
    glow: "You explained your debugging steps in a clear order.",
    grow: "Say what you personally decided, not only what the team did.",
    quote: "I printed the values at each step until I found where it broke.",
  },
  {
    id: "sample-2",
    title: "Mock interview 2",
    date: "Nov 21",
    questions: 5,
    scores: {
      relevance: 3.4,
      completeness: 3.0,
      structure: 2.4,
      specificity: 3.1,
      communication: 3.3,
    },
    glow: "You named a real result from your robotics project.",
    grow: "Finish your story with how it turned out.",
    quote: "Our robot finished the course four seconds faster after my fix.",
  },
  {
    id: "sample-1",
    title: "Mock interview 1",
    date: "Nov 14",
    questions: 4,
    scores: {
      relevance: 3.2,
      completeness: 2.7,
      structure: 2.0,
      specificity: 3.0,
      communication: 3.3,
    },
    glow: "You were honest about what you didn’t know yet.",
    grow: "Lead with your main point, then give one example.",
    quote: "I wasn’t sure at first, so I asked my mentor how she would start.",
  },
];

export const samplePracticeDays = 3;
export const sampleInterviewsLeftToday = 1;

function mean(values: number[]): number {
  return values.reduce((sum, value) => sum + value, 0) / values.length;
}

export function interviewScore(interview: PastInterview): number {
  return mean(Object.values(interview.scores));
}

export function areaAverage(area: AreaId): number {
  return mean(sampleInterviews.map((interview) => interview.scores[area]));
}

export function overallAverage(): number {
  return mean(sampleInterviews.map(interviewScore));
}

export function formatScore(score: number): string {
  return score.toFixed(1);
}
