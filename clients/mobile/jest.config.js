module.exports = {
  preset: "jest-expo",
  setupFilesAfterEnv: ["<rootDir>/jest.setup.ts"],
  clearMocks: true,
  collectCoverageFrom: ["src/**/*.{ts,tsx}", "!src/**/*.d.ts"],
  coverageReporters: ["json-summary", "text", "lcov"],
  testPathIgnorePatterns: ["/node_modules/", "/android/", "/ios/"],
};
