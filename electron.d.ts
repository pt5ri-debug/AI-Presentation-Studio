export {};

declare global {
  interface Window {
    desktop?: {
      getAppVersion: () => string;
    };
  }
}
