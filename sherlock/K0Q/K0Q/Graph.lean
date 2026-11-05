import K0Q.Base

namespace K0Q

structure Node (B : Type) [K0Base B] where
  id : NodeId B
  sort : NodeSort
  attrs : List (AttrName B × Literal B)
  scope : Scope B
  validTime : ValidTime B

structure Edge (B : Type) [K0Base B] where
  id : EdgeId B
  sort : EdgeSort
  tails : List (NodeId B)
  heads : List (NodeId B)
  attrs : List (AttrName B × Literal B)

structure KnowledgeGraph (B : Type) [K0Base B] where
  epoch : NodeId B
  nodes : List (Node B)
  edges : List (Edge B)

def KnowledgeGraph.node? [K0Base B] (g : KnowledgeGraph B) (id : NodeId B) : Option (Node B) :=
  g.nodes.find? (fun n => n.id == id)

def KnowledgeGraph.edge? [K0Base B] (g : KnowledgeGraph B) (id : EdgeId B) : Option (Edge B) :=
  g.edges.find? (fun e => e.id == id)

def KnowledgeGraph.hasNode [K0Base B] (g : KnowledgeGraph B) (id : NodeId B) : Bool :=
  (g.node? id).isSome

def KnowledgeGraph.hasEdge [K0Base B] (g : KnowledgeGraph B) (id : EdgeId B) : Bool :=
  (g.edge? id).isSome

def edgeSortAccepts : EdgeSort → NodeSort → NodeSort → Bool
  | .versionOf, .subjectVersion, .subject => true
  | .precedesVersion, .subjectVersion, .subjectVersion => true
  | .producesRepresentation, .subjectVersion, .representation => true
  | .producesRepresentation, .representation, .representation => true
  | .executesAs, .detectorVersion, .observation => true
  | .usesInput, .subjectVersion, .observation => true
  | .usesInput, .representation, .observation => true
  | .usesInput, .signal, .observation => true
  | .emitsSignal, .observation, .signal => true
  | .assertsAbout, .signal, _ => true
  | _, _, _ => false

def GraphExtends [K0Base B] (g₁ g₂ : KnowledgeGraph B) : Prop :=
  g₁.epoch = g₂.epoch ∧
  (∀ n ∈ g₁.nodes, n ∈ g₂.nodes) ∧
  (∀ e ∈ g₁.edges, e ∈ g₂.edges)

theorem graphExtends_refl [K0Base B] (g : KnowledgeGraph B) : GraphExtends g g := by
  exact ⟨rfl, fun _ h => h, fun _ h => h⟩

theorem graphExtends_trans [K0Base B] {g₁ g₂ g₃ : KnowledgeGraph B}
    (h₁₂ : GraphExtends g₁ g₂) (h₂₃ : GraphExtends g₂ g₃) : GraphExtends g₁ g₃ := by
  refine ⟨h₁₂.1.trans h₂₃.1, ?_, ?_⟩
  · intro n hn; exact h₂₃.2.1 n (h₁₂.2.1 n hn)
  · intro e he; exact h₂₃.2.2 e (h₁₂.2.2 e he)

end K0Q
