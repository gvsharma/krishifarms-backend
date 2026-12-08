export const SITE_NAME = "KrishiFarms";

export const ROUTES = {
  login: "/login",
  dashboard: "/dashboard",
  farmers: "/farmers",
  villages: "/villages",
  farms: "/farms",
  collections: "/collections",
  procurement: "/procurement",
  services: "/field-services",
  payments: "/payments",
  expenses: "/expenses",
  vehicles: "/vehicles",
  hamali: "/hamali",
  buyerDemands: "/buyer-demands",
  myProcurements: "/my-procurements",
  workers: "/workers",
  reports: "/reports",
  analytics: "/analytics",
  settings: "/settings",
  settingsPreferences: "/settings/preferences",
  settingsUsers: "/settings/users",
  settingsVillages: "/settings/villages",
  settingsMasterData: "/settings/master-data",
} as const;

export type AppRoute = (typeof ROUTES)[keyof typeof ROUTES];
