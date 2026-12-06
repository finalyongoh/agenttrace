(function_item name: (identifier) @name.definition.function)
(function_signature_item name: (identifier) @name.definition.function)
(struct_item name: (type_identifier) @name.definition.struct)
(enum_item name: (type_identifier) @name.definition.enum)
(trait_item name: (type_identifier) @name.definition.trait)
(impl_item trait: (type_identifier) @name.reference.trait)
(impl_item trait: (generic_type type: (type_identifier) @name.reference.trait))
(impl_item trait: (scoped_type_identifier) @name.reference.trait)
(impl_item trait: (generic_type type: (scoped_type_identifier) @name.reference.trait))
(call_expression function: (scoped_identifier) @name.reference.qualified)
(call_expression
  function: [
    (identifier) @name.reference.call
    (scoped_identifier name: (identifier) @name.reference.call)
    (field_expression field: (field_identifier) @name.reference.call)
  ])
