import { cn } from "@/lib/utils";
import { Check, CheckCircle, X } from "lucide-react";

interface OptionListProps {
  choices: string[];
  selectedAnswer: string | null;
  correctAnswer: string | null;
  isAnswered: boolean;
  onSelect: (answer: string) => void;
  isMultiSelect?: boolean;
}

/**
 * Option list component with clear visual feedback
 * Supports both single-choice MCQ and multi-select MSQ
 */
export const OptionList = ({
  choices,
  selectedAnswer,
  correctAnswer,
  isAnswered,
  onSelect,
  isMultiSelect = false,
}: OptionListProps) => {
  const getOptionLabel = (index: number): string => {
    return String.fromCharCode(65 + index); // A, B, C, D
  };

  const cleanChoice = (choice: string): string =>
    choice.replace(/^\([A-D]\)\s*/i, "").trim().toLowerCase();

  const isOptionCorrect = (choice: string, index: number): boolean => {
    if (!correctAnswer) return false;
    const label = getOptionLabel(index);
    const cleanedChoice = cleanChoice(choice);
    const tokens = correctAnswer
      .split(";")
      .map((s) => s.trim())
      .filter(Boolean);

    return tokens.some((tok) => {
      const cleanedTok = tok.replace(/^\([A-D]\)\s*/i, "").trim().toLowerCase();
      return (
        tok === `(${label})` ||
        tok === `Option ${label}` ||
        tok.toUpperCase() === label ||
        cleanedTok === cleanedChoice ||
        (cleanedChoice.length >= 6 && cleanedTok.includes(cleanedChoice.substring(0, 20)))
      );
    });
  };

  const selectedTokens = (selectedAnswer || "")
    .split(";")
    .map((s) => s.trim())
    .filter(Boolean);

  const isSelected = (choice: string, index: number): boolean => {
    if (!selectedAnswer) return false;
    const label = getOptionLabel(index);
    return selectedTokens.some(
      (tok) =>
        tok === choice ||
        tok === `(${label})` ||
        tok === `Option ${label}` ||
        tok.toUpperCase() === label
    );
  };

  const handleToggle = (index: number) => {
    const labelToken = `(${getOptionLabel(index)})`;
    if (!isMultiSelect) {
      onSelect(labelToken);
      return;
    }
    const currentSet = new Set(selectedTokens);
    if (currentSet.has(labelToken)) {
      currentSet.delete(labelToken);
    } else {
      currentSet.add(labelToken);
    }
    const ordered = Array.from(currentSet).sort();
    onSelect(ordered.join("; "));
  };

  return (
    <div className="space-y-2">
      {isMultiSelect && (
        <p className="text-xs font-semibold uppercase tracking-wider text-amber-700 bg-amber-50 border border-amber-200 rounded-md px-3 py-1.5 inline-block">
          MSQ — Select ALL correct options
        </p>
      )}
      <div className="grid md:grid-cols-2 gap-4" role={isMultiSelect ? "group" : "radiogroup"} aria-label="Answer options">
        {choices.map((choice, index) => {
          const label = getOptionLabel(index);
          const selected = isSelected(choice, index);
          const correct = isOptionCorrect(choice, index);
          const showCorrect = isAnswered && correct;
          const dim = isAnswered && !selected && !correct;

          return (
            <button
              key={index}
              onClick={() => !isAnswered && handleToggle(index)}
              disabled={isAnswered}
              role={isMultiSelect ? "checkbox" : "radio"}
              aria-checked={selected}
              className={cn(
                "relative group flex items-center gap-4 w-full text-left p-5",
                "rounded-xl border transition-all duration-200 shadow-sm",
                selected && !isAnswered && "bg-blue-50 border-blue-500 ring-1 ring-blue-500 text-blue-900 shadow-md",
                !selected && !isAnswered && "bg-white border-slate-200 text-slate-700 hover:border-blue-300 hover:bg-slate-50 hover:shadow",
                showCorrect && "bg-emerald-50 border-emerald-500 text-emerald-900 ring-1 ring-emerald-500",
                isAnswered && selected && !correct && "bg-red-50 border-red-500 text-red-900 ring-1 ring-red-500",
                dim && "opacity-40 grayscale"
              )}
            >
              <span className={cn(
                "flex items-center justify-center w-8 h-8 rounded-lg text-xs font-bold transition-colors",
                selected && !isAnswered ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-500 group-hover:bg-slate-200",
                showCorrect && "bg-emerald-600 text-white",
                isAnswered && selected && !correct && "bg-red-600 text-white"
              )}>
                {label}
              </span>

              <span className={cn(
                "font-medium text-base leading-relaxed flex-1",
                selected && !isAnswered ? "text-blue-900" : "text-slate-700",
                showCorrect && "text-emerald-900",
                isAnswered && selected && !correct && "text-red-900"
              )}>
                {choice.replace(/^\([A-D]\)\s*/, "")}
              </span>

              <div className="ml-auto flex-shrink-0">
                {showCorrect && <CheckCircle className="w-5 h-5 text-emerald-600" />}
                {isAnswered && selected && !correct && <X className="w-5 h-5 text-red-600" />}
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
};
