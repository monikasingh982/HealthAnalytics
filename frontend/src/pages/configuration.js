export function readConfiguration(json, available) {
  const decoded = JSON.parse(json);
  const settings = decoded?.settings?.application === "HealthAnalytics" ? decoded.settings : decoded;
  if (settings?.application !== "HealthAnalytics" || settings.configuration_version !== "1.0") {
    throw new Error("Choose a HealthAnalytics configuration JSON file (version 1.0).");
  }
  const { numeric_variables: numeric, group_variables: groups, confidence } = settings;
  if (![0.90, 0.95, 0.99].includes(confidence)) throw new Error("Unsupported confidence level.");
  for (const [names, options] of [[numeric, available.numeric_variables], [groups, available.categorical_variables]]) {
    if (!Array.isArray(names) || names.some(n => typeof n !== "string") || new Set(names).size !== names.length) {
      throw new Error("The configuration has missing or duplicate variable names.");
    }
    const missing = names.filter(n => !options.includes(n));
    if (missing.length) throw new Error("Unavailable for this dataset or role — " + missing.join(", "));
  }
  if (!numeric.length) throw new Error("Choose a configuration with a numerical variable.");
  return { numeric, groups, confidence: confidence.toFixed(2) };
}
