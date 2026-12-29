import test from "node:test";
import assert from "node:assert/strict";
import { readConfiguration } from "../src/pages/configuration.js";

const available = { numeric_variables: ["age", "readmitted"], categorical_variables: ["gender", "readmitted"] };
const sample = {
  application: "HealthAnalytics", configuration_version: "1.0", dataset_name: "another.csv",
  numeric_variables: ["age", "readmitted"], group_variables: ["readmitted"], confidence: 0.9,
};

test("restores compatible settings on a different dataset", () => {
  assert.deepEqual(readConfiguration(JSON.stringify(sample), available), {
    numeric: ["age", "readmitted"], groups: ["readmitted"], confidence: "0.90",
  });
});

test("rejects damaged, incompatible and duplicate settings", () => {
  assert.throws(() => readConfiguration("{", available));
  for (const change of [
    {numeric_variables: []}, {group_variables: ["unknown"]}, {numeric_variables: ["age", "age"]},
    {group_variables: null}, {numeric_variables: [null]}, {confidence: 95}, {configuration_version: "2.0"},
  ]) {
    assert.throws(() => readConfiguration(JSON.stringify({...sample, ...change}), available));
  }
});
