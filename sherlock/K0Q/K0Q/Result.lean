import K0Q.QueryTyping

namespace K0Q

structure QueryResult (B : Type) [K0Base B] where
  epoch : NodeId B
  nodeRoles : List (Node B × Role)
  edgeRoles : List (Edge B × Role)
  projectedAttrs : List (AttrName B)
  closureMode : ClosureMode

def QueryResult.empty [K0Base B] (g : KnowledgeGraph B) : QueryResult B :=
  { epoch := g.epoch, nodeRoles := [], edgeRoles := [], projectedAttrs := [],
    closureMode := .open }

def nodeIds [K0Base B] (r : QueryResult B) : List (NodeId B) :=
  r.nodeRoles.map (fun entry => entry.1.id)

def edgeIds [K0Base B] (r : QueryResult B) : List (EdgeId B) :=
  r.edgeRoles.map (fun entry => entry.1.id)

def ResultValid [K0Base B] (g : KnowledgeGraph B) (r : QueryResult B) : Prop :=
  r.epoch = g.epoch ∧
  (∀ n role, (n, role) ∈ r.nodeRoles → n ∈ g.nodes) ∧
  (∀ e role, (e, role) ∈ r.edgeRoles →
    e ∈ g.edges ∧
    (∀ id ∈ e.tails, id ∈ nodeIds r) ∧
    (∀ id ∈ e.heads, id ∈ nodeIds r))

theorem empty_valid [K0Base B] (g : KnowledgeGraph B) :
    ResultValid g (QueryResult.empty g) := by
  simp [ResultValid, QueryResult.empty]

end K0Q
