"use client";

import { CircleHelp } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import type { Answers, Question } from "@/types/api";

interface Props {
  questions: Question[];
  onAnswer: (answers: Answers) => void;
  busy?: boolean;
}

/**
 * The agent's questions (missing facts or conflicts with the journal).
 * Every question can be skipped — the agent then reports it instead of guessing.
 */
export function QuestionCard({ questions, onAnswer, busy }: Props) {
  const [answers, setAnswers] = useState<Answers>(() =>
    Object.fromEntries(questions.map((q) => [q.id, q.kind === "choice" ? q.recommended : null])),
  );
  const set = (id: string, value: string | null) => setAnswers((previous) => ({ ...previous, [id]: value }));
  const answered = Object.values(answers).filter((value) => value && value.trim()).length;

  return (
    <section className="ml-8 rounded-2xl border bg-card p-4">
      <header className="mb-4 flex items-center gap-2 text-sm font-medium">
        <CircleHelp className="size-4" />
        {questions.length === 1 ? "The agent needs one answer" : `The agent needs ${questions.length} answers`}
      </header>
      <ol className="space-y-5">
        {questions.map((question, index) => (
          <li key={question.id} className="space-y-2">
            <p className="text-sm">
              <span className="mr-2 font-mono text-xs text-muted-foreground">{index + 1}.</span>
              {question.prompt}
            </p>
            {question.kind === "choice" ? (
              <div className="flex flex-wrap gap-2">
                {question.options.map((option) => (
                  <Button
                    key={option.id}
                    type="button"
                    size="sm"
                    variant={answers[question.id] === option.id ? "default" : "outline"}
                    onClick={() => set(question.id, option.id)}
                  >
                    {option.label}
                    {question.recommended === option.id && <span className="font-mono text-[10px] opacity-70">recommended</span>}
                  </Button>
                ))}
              </div>
            ) : (
              <Textarea
                value={answers[question.id] ?? ""}
                onChange={(event) => set(question.id, event.target.value)}
                placeholder={question.placeholder || "Your answer — or leave empty to skip"}
                className="min-h-10 text-sm"
              />
            )}
            {question.kind === "choice" && question.allow_skip && (
              <button
                type="button"
                onClick={() => set(question.id, null)}
                className={cn("text-xs text-muted-foreground underline-offset-2 hover:underline", answers[question.id] === null && "text-foreground")}
              >
                Skip this question
              </button>
            )}
          </li>
        ))}
      </ol>
      <footer className="mt-5 flex items-center justify-between gap-2">
        <span className="font-mono text-xs text-muted-foreground">{answered}/{questions.length} answered · unanswered = skipped</span>
        <Button disabled={busy} onClick={() => onAnswer(answers)}>Continue</Button>
      </footer>
    </section>
  );
}
