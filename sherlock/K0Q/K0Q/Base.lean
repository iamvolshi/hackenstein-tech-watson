namespace K0Q

class K0Base (B : Type) where
  NodeId : Type
  EdgeId : Type
  AttrName : Type
  Literal : Type
  Scope : Type
  Time : Type
  [nodeIdDecEq : DecidableEq NodeId]
  [edgeIdDecEq : DecidableEq EdgeId]
  [attrNameDecEq : DecidableEq AttrName]
  [literalDecEq : DecidableEq Literal]
  [scopeDecEq : DecidableEq Scope]
  [timeDecEq : DecidableEq Time]
  scopeContains : Scope → Scope → Bool
  timeIntersects : Time → Time → Bool

abbrev NodeId (B : Type) [K0Base B] := K0Base.NodeId B
abbrev EdgeId (B : Type) [K0Base B] := K0Base.EdgeId B
abbrev AttrName (B : Type) [K0Base B] := K0Base.AttrName B
abbrev Literal (B : Type) [K0Base B] := K0Base.Literal B
abbrev Scope (B : Type) [K0Base B] := K0Base.Scope B
abbrev Time (B : Type) [K0Base B] := K0Base.Time B

inductive NodeSort
  | subject | subjectVersion | representation
  | detectorVersion | observation | signal
  deriving DecidableEq, Repr

inductive EdgeSort
  | versionOf | precedesVersion | producesRepresentation
  | executesAs | usesInput | emitsSignal | assertsAbout
  deriving DecidableEq, Repr

inductive ValidTime (B : Type) [K0Base B]
  | known (value : Time B)
  | unknown
  deriving DecidableEq

inductive Role | core | closure
  deriving DecidableEq, Repr

inductive ClosureMode | open | provenance | boundary
  deriving DecidableEq, Repr

def roleJoin : Role → Role → Role
  | .core, _ | _, .core => .core
  | _, _ => .closure

theorem roleJoin_comm (a b : Role) : roleJoin a b = roleJoin b a := by
  cases a <;> cases b <;> rfl

end K0Q
