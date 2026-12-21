import { SignIn, SignUp } from '@clerk/react';
import { useState } from 'react';

interface AuthPageProps {
  defaultMode?: 'signin' | 'signup';
}

const clerkAppearance = {
  elements: {
    rootBox: 'w-full',
    card: 'shadow-none border border-outline-variant rounded bg-surface p-6 w-full',
    headerTitle: 'font-headline text-headline-md text-on-surface',
    headerSubtitle: 'font-body text-body-sm text-on-surface-variant',
    socialButtonsBlockButton:
      'border border-outline-variant rounded bg-surface text-on-surface hover:bg-surface-container-low shadow-none',
    formButtonPrimary:
      'bg-primary text-on-primary rounded shadow-none hover:opacity-90 font-label text-label-lg',
    formFieldInput:
      'rounded border border-outline-variant bg-surface text-on-surface focus:border-primary focus:ring-1 focus:ring-primary',
    formFieldLabel: 'font-label text-label-md text-on-surface',
    footerActionLink: 'text-primary hover:underline font-label text-label-md',
  },
};

export function AuthPage({ defaultMode = 'signin' }: AuthPageProps) {
  const [mode, setMode] = useState<'signin' | 'signup'>(defaultMode);

  return (
    <div className="bg-surface text-on-surface font-body min-h-screen flex flex-col items-center justify-center px-6 py-12">
      <main className="w-full max-w-sm flex flex-col gap-6">
        <div className="flex items-center justify-between">
          <span className="font-headline text-headline-lg text-on-surface">
            SkillProof
          </span>
          <div
            className="flex items-center gap-1 border border-outline-variant rounded p-0.5 bg-surface-container-low"
            role="group"
            aria-label="Authentication mode"
          >
            <button
              type="button"
              onClick={() => setMode('signin')}
              className={`px-2.5 py-0.5 rounded-xs font-label text-label-sm ${
                mode === 'signin'
                  ? 'bg-surface text-on-surface border border-outline-variant'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => setMode('signup')}
              className={`px-2.5 py-0.5 rounded-xs font-label text-label-sm ${
                mode === 'signup'
                  ? 'bg-surface text-on-surface border border-outline-variant'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Sign up
            </button>
          </div>
        </div>

        {mode === 'signin' ? (
          <SignIn
            routing="hash"
            fallbackRedirectUrl="/dashboard"
            appearance={clerkAppearance}
          />
        ) : (
          <SignUp
            routing="hash"
            fallbackRedirectUrl="/dashboard"
            appearance={clerkAppearance}
          />
        )}
      </main>
    </div>
  );
}
