import { UserButton, useUser } from '@clerk/react';
import { Moon, Sun } from 'lucide-react';
import { Link, NavLink } from 'react-router-dom';
import { useTheme } from '../lib/theme';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/challenges', label: 'Challenges' },
  { to: '/submissions', label: 'Submissions' },
  { to: '/reports', label: 'Reports' },
  { to: '/skills', label: 'Skills' },
];

interface LayoutProps {
  children: React.ReactNode;
  fullWidth?: boolean;
}

export function Layout({ children, fullWidth = false }: LayoutProps) {
  const { isSignedIn } = useUser();
  const { theme, toggleTheme } = useTheme();

  return (
    <div
      className={`bg-surface text-on-surface font-body flex flex-col ${
        fullWidth ? 'h-screen overflow-hidden' : 'min-h-screen'
      }`}
    >
      <header className="h-12 bg-surface border-b border-outline-variant px-8 flex items-center justify-between shrink-0">
        <div className="flex items-center gap-8 h-full">
          <Link
            to="/dashboard"
            className="font-headline text-headline-sm text-on-surface tracking-tight"
          >
            SkillProof
          </Link>
          <nav aria-label="Primary navigation" className="flex items-center gap-6 h-full">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `h-full inline-flex items-center border-b-2 font-label text-label-lg transition-colors duration-100 ease-out ${
                    isActive
                      ? 'border-primary text-on-surface'
                      : 'border-transparent text-on-surface-variant hover:text-on-surface'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={
              theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'
            }
            title={
              theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'
            }
            className="inline-flex items-center justify-center w-8 h-8 rounded border border-outline-variant bg-surface text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low transition-colors"
          >
            {theme === 'dark' ? (
              <Sun className="w-4 h-4" />
            ) : (
              <Moon className="w-4 h-4" />
            )}
          </button>
          {isSignedIn ? (
            <UserButton />
          ) : (
            <Link
              to="/sign-in"
              className="px-3 py-1 rounded border border-outline-variant bg-surface text-on-surface font-label text-label-md hover:bg-surface-container-low"
            >
              Sign in
            </Link>
          )}
        </div>
      </header>

      {fullWidth ? (
        children
      ) : (
        <main className="flex-1 w-full max-w-7xl mx-auto px-8 py-6">
          {children}
        </main>
      )}
    </div>
  );
}
