const path = require("path");
module.exports = {
  ch: 1,
  title: "Розділ 1. Аналіз предметної області",
  out: path.join(__dirname, "..", "chapters", "1_review", "Розділ_1_Аналітичний_огляд.docx"),
  bibTitle: "СПИСОК ВИКОРИСТАНИХ ДЖЕРЕЛ ДО РОЗДІЛУ 1",
  registry: path.join(__dirname, "..", "notes", "01_sources_registry.md"),
  blocks: require("./content.js"),
};
