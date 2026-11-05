import K0Q.GraphValidity

namespace K0Q

abbrev ParamName := String

inductive ParamType | nodeId | edgeId | literal | scope | time
  deriving DecidableEq, Repr

inductive ParamValue (B : Type) [K0Base B]
  | nodeId (value : NodeId B)
  | edgeId (value : EdgeId B)
  | literal (value : Literal B)
  | scope (value : Scope B)
  | time (value : Time B)
  deriving DecidableEq

def ParamValue.type [K0Base B] : ParamValue B → ParamType
  | .nodeId _ => .nodeId | .edgeId _ => .edgeId
  | .literal _ => .literal | .scope _ => .scope | .time _ => .time

abbrev ParamContext := List (ParamName × ParamType)
abbrev Env (B : Type) [K0Base B] := List (ParamName × ParamValue B)

def Env.lookup [K0Base B] (η : Env B) (name : ParamName) : Option (ParamValue B) :=
  (η.find? (fun entry => entry.1 == name)).map Prod.snd

def EnvValid [K0Base B] (Δ : ParamContext) (η : Env B) : Prop :=
  ∀ name ty, (name, ty) ∈ Δ → ∃ value, η.lookup name = some value ∧ value.type = ty

end K0Q
