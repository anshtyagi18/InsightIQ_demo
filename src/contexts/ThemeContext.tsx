import { createContext, useContext, useState, useEffect, useCallback, useMemo, ReactNode } from 'react';
import { dbStorage } from '../services/db-storage.service';
import { enhancedUI, UIPreferences } from '../services/enhanced-ui.service';

type Theme = 'dark' | 'light';

interface ThemeContextType {
  theme: Theme;
  toggleTheme: () => void;
  sidebarCollapsed: boolean;
  toggleSidebar: () => Promise<void>;
  isLoading: boolean;
  preferences: UIPreferences;
  updatePreferences: (newPrefs: Partial<UIPreferences>) => Promise<void>;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setTheme] = useState<Theme>(() => {
    if (typeof window !== 'undefined') {
      const saved = localStorage.getItem('theme');
      if (saved === 'light' || saved === 'dark') return saved;
      return document.documentElement.classList.contains('light') ? 'light' : 'dark';
    }
    return 'dark';
  });

  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [preferences, setPreferences] = useState<UIPreferences>({
    theme: 'dark',
    animations: true,
    reducedMotion: false,
    sidebarCollapsed: false,
    density: 'normal',
    fontSize: 'medium',
    contrast: 'normal'
  });

  const toggleTheme = useCallback(() => {
    setTheme(prevTheme => {
      const nextTheme = prevTheme === 'dark' ? 'light' : 'dark';
      const root = document.documentElement;
      if (nextTheme === 'light') {
        root.classList.remove('dark');
        root.classList.add('light');
        root.setAttribute('data-theme', 'light');
        localStorage.setItem('theme', 'light');
      } else {
        root.classList.remove('light');
        root.classList.add('dark');
        root.setAttribute('data-theme', 'dark');
        localStorage.setItem('theme', 'dark');
      }

      setPreferences(prev => {
        const updated = { ...prev, theme: nextTheme };
        enhancedUI.applyUIPreferences(updated).catch(() => {});
        return updated;
      });

      return nextTheme;
    });
  }, []);

  const toggleSidebar = useCallback(async () => {
    try {
      // Find sidebar element for animation (cached lookup)
      const sidebarElement = document.querySelector('[data-sidebar]') as HTMLElement;
      
      if (sidebarElement) {
        // Use enhanced UI service for smooth sidebar animation
        const newCollapsed = await enhancedUI.toggleSidebar(sidebarElement, sidebarCollapsed);
        setSidebarCollapsed(newCollapsed);
        
        // Update preferences state efficiently
        setPreferences(prev => ({ ...prev, sidebarCollapsed: newCollapsed }));
      } else {
        // Fallback: instant toggle
        const newCollapsed = !sidebarCollapsed;
        setSidebarCollapsed(newCollapsed);
        
        // Save to database (debounced)
        await dbStorage.setItem('sidebar-collapsed', JSON.stringify(newCollapsed));
      }
    } catch (error) {
      console.warn('⚠️ Sidebar toggle failed:', error);
      // Fallback: instant toggle with localStorage
      const newCollapsed = !sidebarCollapsed;
      setSidebarCollapsed(newCollapsed);
      localStorage.setItem('sidebar-collapsed', JSON.stringify(newCollapsed));
    }
  }, [sidebarCollapsed]);

  const updatePreferences = useCallback(async (newPrefs: Partial<UIPreferences>) => {
    try {
      const currentTheme = theme;
      const updatedPrefs: UIPreferences = { ...preferences, ...newPrefs, theme: newPrefs.theme || currentTheme };
      
      // Use functional state update for better performance
      setPreferences(prev => {
        const mergedPrefs = { ...prev, ...updatedPrefs };
        
        // Apply preferences using enhanced UI service (async, non-blocking)
        enhancedUI.applyUIPreferences(mergedPrefs).catch(error => {
          console.warn('⚠️ Failed to apply preferences:', error);
        });
        
        return mergedPrefs;
      });
      
      // Update sidebar state if changed
      if (updatedPrefs.sidebarCollapsed !== undefined && updatedPrefs.sidebarCollapsed !== sidebarCollapsed) {
        setSidebarCollapsed(updatedPrefs.sidebarCollapsed);
      }
      
      console.log('✅ UI preferences updated:', updatedPrefs);
    } catch (error) {
      console.warn('⚠️ Failed to update preferences:', error);
    }
  }, [sidebarCollapsed, preferences, theme]);

  // Load saved preferences on component mount
  useEffect(() => {
    let isMounted = true;

    const loadUserPreferences = async () => {
      setIsLoading(true);
      
      try {
        // Initialize enhanced UI service and load preferences
        const loadedPrefs = await enhancedUI.initialize();
        
        if (isMounted) {
          const currentTheme = (typeof window !== 'undefined' && localStorage.getItem('theme') === 'light') ? 'light' : (loadedPrefs.theme || 'dark');
          const finalPrefs = { ...loadedPrefs, theme: currentTheme as Theme };
          setPreferences(finalPrefs);
          setTheme(currentTheme as Theme);
          setSidebarCollapsed(finalPrefs.sidebarCollapsed);
          
          console.log(`🎨 Loaded UI preferences:`, finalPrefs);
        }
        
      } catch (error) {
        console.warn('⚠️ Failed to load preferences, using fallbacks:', error);
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    };

    loadUserPreferences();

    return () => {
      isMounted = false;
    };
  }, [sidebarCollapsed]);

  // Memoized context value for performance optimization
  const contextValue = useMemo(() => ({
    theme,
    toggleTheme,
    sidebarCollapsed,
    toggleSidebar,
    isLoading,
    preferences,
    updatePreferences
  }), [theme, toggleTheme, sidebarCollapsed, toggleSidebar, isLoading, preferences, updatePreferences]);

  return (
    <ThemeContext.Provider value={contextValue}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (context === undefined) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
}
