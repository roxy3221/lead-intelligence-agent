const PACKETS = [
  {
    "name": "Lattice Kite",
    "domain": "latticekite.example",
    "evidence": "We opened a sales office in Alder Bay to serve overseas customers.",
    "extractTokens": 1140,
    "judgeTokens": 1383,
    "finding": {
      "company": "Lattice Kite",
      "domain": "latticekite.example",
      "signal": "opened a sales office in Alder Bay to serve overseas customers",
      "quote": "We opened a sales office in Alder Bay to serve overseas customers."
    },
    "verdict": {
      "relevance": 2,
      "specificity": 2,
      "commitment": 2,
      "rationale": "Sales activity underway.",
      "score": 6,
      "route": "deliver"
    },
    "status": "delivered",
    "reason": null
  },
  {
    "name": "Lattice Kite",
    "domain": "WWW.LatticeKite.Example.",
    "evidence": "We opened a sales office in Alder Bay to serve overseas customers.",
    "extractTokens": 1140,
    "judgeTokens": 1383,
    "finding": {
      "company": "Lattice Kite",
      "domain": "latticekite.example",
      "signal": "opened a sales office in Alder Bay to serve overseas customers",
      "quote": "We opened a sales office in Alder Bay to serve overseas customers."
    },
    "verdict": {
      "relevance": 2,
      "specificity": 2,
      "commitment": 2,
      "rationale": "Sales activity underway.",
      "score": 6,
      "route": "deliver"
    },
    "status": "delivered",
    "reason": null
  },
  {
    "name": "Copper Thistle",
    "domain": "copperthistle.example",
    "evidence": "We plan to open a sales office in Alder Bay.",
    "extractTokens": 1122,
    "judgeTokens": 1325,
    "finding": {
      "company": "Copper Thistle",
      "domain": "copperthistle.example",
      "signal": "plan to open a sales office in Alder Bay",
      "quote": "We plan to open a sales office in Alder Bay."
    },
    "verdict": {
      "relevance": 1,
      "specificity": 2,
      "commitment": 1,
      "rationale": "Planned sales activity.",
      "score": 4,
      "route": "review"
    },
    "status": "review",
    "reason": null
  },
  {
    "name": "Velvet Spindle",
    "domain": "velvetspindle.example",
    "evidence": "We updated our office stationery.",
    "extractTokens": 1111,
    "judgeTokens": 1292,
    "finding": {
      "company": "Velvet Spindle",
      "domain": "velvetspindle.example",
      "signal": "updated our office stationery",
      "quote": "We updated our office stationery."
    },
    "verdict": {
      "relevance": 0,
      "specificity": 0,
      "commitment": 0,
      "rationale": "No affirmative sales expansion signal.",
      "score": 0,
      "route": "reject"
    },
    "status": "rejected",
    "reason": null
  },
  {
    "name": "Marble Gull",
    "domain": "marblegull.example",
    "evidence": "We are testing a new label printer.",
    "extractTokens": 1107,
    "judgeTokens": 1286,
    "finding": {
      "company": "Marble Gull",
      "domain": "marblegull.example",
      "signal": "are testing a new label printer",
      "quote": "We are testing a new label printer."
    },
    "verdict": {
      "relevance": 0,
      "specificity": 0,
      "commitment": 0,
      "rationale": "No affirmative sales expansion signal.",
      "score": 0,
      "route": "reject"
    },
    "status": "rejected",
    "reason": null
  },
  {
    "name": "Mallow Finch",
    "domain": "mallowfinch.example",
    "evidence": "Copper Thistle opened a sales office in Alder Bay to serve overseas customers.",
    "extractTokens": 1152,
    "judgeTokens": 0,
    "finding": null,
    "verdict": null,
    "status": "quarantined",
    "reason": "subject_unverified"
  },
  {
    "name": "Ochre Tern",
    "domain": "ochretern.example",
    "evidence": "We didn’t open a sales office in Alder Bay to serve overseas customers.",
    "extractTokens": 1143,
    "judgeTokens": 1396,
    "finding": {
      "company": "Ochre Tern",
      "domain": "ochretern.example",
      "signal": "didn’t open a sales office in Alder Bay to serve overseas customers",
      "quote": "We didn’t open a sales office in Alder Bay to serve overseas customers."
    },
    "verdict": {
      "relevance": 0,
      "specificity": 0,
      "commitment": 0,
      "rationale": "No affirmative sales expansion signal.",
      "score": 0,
      "route": "reject"
    },
    "status": "rejected",
    "reason": null
  },
  {
    "name": "Silver Bobbin",
    "domain": "silverbobbin.example",
    "evidence": "We plan to open a sales office in Alder Bay to serve overseas customers.",
    "extractTokens": 1148,
    "judgeTokens": 1405,
    "finding": {
      "company": "Silver Bobbin",
      "domain": "silverbobbin.example",
      "signal": "plan to open a sales office in Alder Bay to serve overseas customers",
      "quote": "We plan to open a sales office in Alder Bay to serve overseas customers."
    },
    "verdict": {
      "relevance": 2,
      "specificity": 2,
      "commitment": 1,
      "rationale": "Planned sales activity.",
      "score": 5,
      "route": "review"
    },
    "status": "review",
    "reason": null
  }
];
