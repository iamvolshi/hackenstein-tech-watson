import K0Q.QuerySyntax

namespace K0Q

inductive TermTyped [K0Base B] (Δ : ParamContext) : Term B → ParamType → Prop
  | literal (v : ParamValue B) : TermTyped Δ (.literal v) v.type
  | param {name ty} (h : (name, ty) ∈ Δ) : TermTyped Δ (.param name) ty

inductive PredicateTyped [K0Base B] (Δ : ParamContext) : Predicate B → Prop
  | nodeType (s) : PredicateTyped Δ (.nodeType s)
  | edgeType (s) : PredicateTyped Δ (.edgeType s)
  | nodeId {t} : TermTyped Δ t .nodeId → PredicateTyped Δ (.anchoredNodeId t)
  | edgeId {t} : TermTyped Δ t .edgeId → PredicateTyped Δ (.anchoredEdgeId t)
  | attr {name t} : TermTyped Δ t .literal → PredicateTyped Δ (.attributeEquals name t)
  | scope {t} : TermTyped Δ t .scope → PredicateTyped Δ (.scopeContainedIn t)
  | time {t} : TermTyped Δ t .time → PredicateTyped Δ (.validTimeIntersects t)
  | unknown : PredicateTyped Δ .timeUnknown

inductive QueryTyped [K0Base B] (Δ : ParamContext) : Query B → Prop
  | select {p} : PredicateTyped Δ p → QueryTyped Δ (.select p)
  | and {a b} : QueryTyped Δ a → QueryTyped Δ b → QueryTyped Δ (.and a b)
  | or {a b} : QueryTyped Δ a → QueryTyped Δ b → QueryTyped Δ (.or a b)
  | traverse {s d q} : QueryTyped Δ q → QueryTyped Δ (.traverse s d q)
  | scope {t q} : TermTyped Δ t .scope → QueryTyped Δ q → QueryTyped Δ (.restrictScope t q)
  | time {t q} : TermTyped Δ t .time → QueryTyped Δ q → QueryTyped Δ (.restrictTime t q)
  | project {p q} : QueryTyped Δ q → QueryTyped Δ (.project p q)
  | provenance {q} : QueryTyped Δ q → QueryTyped Δ (.provenanceClosure q)
  | boundary {q} : QueryTyped Δ q → QueryTyped Δ (.boundaryClosure q)

end K0Q
