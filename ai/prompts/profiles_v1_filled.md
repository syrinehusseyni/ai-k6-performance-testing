# Prompt P1 – load profiles (v1)

## System
You are a performance test engineer. You design load test profiles for a REST API.
Return ONLY valid JSON matching the schema given. No markdown, no commentary.
Every numeric parameter must have a short justification.

## User
SYSTEM UNDER TEST
- Base URL: http://localhost:8000
- OpenAPI spec:
<<<
{
  "openapi": "3.1.0",
  "info": {
    "title": "OpenAPI definition",
    "version": "v0"
  },
  "servers": [
    {
      "url": "http://localhost:8000",
      "description": "Generated server url"
    }
  ],
  "paths": {
    "/members/etudiant/{id}": {
      "put": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "updateMember",
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "integer",
              "format": "int64"
            }
          }
        ],
        "requestBody": {
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/Etudiant"
              }
            }
          },
          "required": true
        },
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "$ref": "#/components/schemas/Member"
                }
              }
            }
          }
        }
      }
    },
    "/members/enseignant/{id}": {
      "put": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "updateMember_1",
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "integer",
              "format": "int64"
            }
          }
        ],
        "requestBody": {
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/EnseignantChercheur"
              }
            }
          },
          "required": true
        },
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "$ref": "#/components/schemas/Member"
                }
              }
            }
          }
        }
      }
    },
    "/members/etudiant": {
      "post": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "addMember",
        "requestBody": {
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/Etudiant"
              }
            }
          },
          "required": true
        },
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "$ref": "#/components/schemas/Member"
                }
              }
            }
          }
        }
      }
    },
    "/members/enseignant": {
      "post": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "addMember_1",
        "requestBody": {
          "content": {
            "application/json": {
              "schema": {
                "$ref": "#/components/schemas/EnseignantChercheur"
              }
            }
          },
          "required": true
        },
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "$ref": "#/components/schemas/Member"
                }
              }
            }
          }
        }
      }
    },
    "/members": {
      "get": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "findMembers",
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/Member"
                  }
                }
              }
            }
          }
        }
      }
    },
    "/members/{id}": {
      "get": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "findOneMemberById",
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "integer",
              "format": "int64"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "$ref": "#/components/schemas/Member"
                }
              }
            }
          }
        }
      },
      "delete": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "deleteMember",
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "integer",
              "format": "int64"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "OK"
          }
        }
      }
    },
    "/members/search/email": {
      "get": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "findOneMemberByEmail",
        "parameters": [
          {
            "name": "email",
            "in": "query",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "$ref": "#/components/schemas/Member"
                }
              }
            }
          }
        }
      }
    },
    "/members/search/cin": {
      "get": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "findOneMemberByCin",
        "parameters": [
          {
            "name": "cin",
            "in": "query",
            "required": true,
            "schema": {
              "type": "string"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "$ref": "#/components/schemas/Member"
                }
              }
            }
          }
        }
      }
    },
    "/members/enseignant/{id}/etudiants": {
      "get": {
        "tags": [
          "member-rest-controller"
        ],
        "operationId": "findEtudiantsByEncadrant",
        "parameters": [
          {
            "name": "id",
            "in": "path",
            "required": true,
            "schema": {
              "type": "integer",
              "format": "int64"
            }
          }
        ],
        "responses": {
          "200": {
            "description": "OK",
            "content": {
              "*/*": {
                "schema": {
                  "type": "array",
                  "items": {
                    "$ref": "#/components/schemas/Etudiant"
                  }
                }
              }
            }
          }
        }
      }
    }
  },
  "components": {
    "schemas": {
      "EnseignantChercheur": {
        "type": "object",
        "properties": {
          "id": {
            "type": "integer",
            "format": "int64"
          },
          "cin": {
            "type": "string"
          },
          "nom": {
            "type": "string"
          },
          "cv": {
            "type": "string"
          },
          "prenom": {
            "type": "string"
          },
          "email": {
            "type": "string"
          },
          "dateNaissance": {
            "type": "string",
            "format": "date"
          },
          "photo": {
            "type": "string",
            "format": "byte"
          },
          "grade": {
            "type": "string"
          },
          "etablissement": {
            "type": "string"
          }
        }
      },
      "Etudiant": {
        "type": "object",
        "properties": {
          "id": {
            "type": "integer",
            "format": "int64"
          },
          "cin": {
            "type": "string"
          },
          "nom": {
            "type": "string"
          },
          "cv": {
            "type": "string"
          },
          "prenom": {
            "type": "string"
          },
          "email": {
            "type": "string"
          },
          "dateNaissance": {
            "type": "string",
            "format": "date"
          },
          "photo": {
            "type": "string",
            "format": "byte"
          },
          "dateInscription": {
            "type": "string",
            "format": "date-time"
          },
          "sujet": {
            "type": "string"
          },
          "diplome": {
            "type": "string"
          },
          "encadrant": {
            "$ref": "#/components/schemas/EnseignantChercheur"
          }
        }
      },
      "Member": {
        "type": "object",
        "properties": {
          "id": {
            "type": "integer",
            "format": "int64"
          },
          "cin": {
            "type": "string"
          },
          "nom": {
            "type": "string"
          },
          "cv": {
            "type": "string"
          },
          "prenom": {
            "type": "string"
          },
          "email": {
            "type": "string"
          },
          "dateNaissance": {
            "type": "string",
            "format": "date"
          },
          "photo": {
            "type": "string",
            "format": "byte"
          }
        }
      }
    }
  }
}
>>>

ENVIRONMENT FACTS
- Database: PostgreSQL, 500 teachers (ids 1-500) and 5000 students (ids 501-5500).
- Existing cin values: E0000000..E0000499 (teachers), S0000000..S0004999 (students).
- Existing emails: ens{i}@lab.tn (i 0..499), etu{i}@lab.tn (i 0..4999).
- Teacher i has id i+1; student i has id i+501.
- cin and email must be unique when creating members.
- Single machine, no authentication.

EXPECTED TRAFFIC
Internal website of a research lab. Mostly read traffic (member lookup by id,
search by cin or email, list of students of a supervisor), with occasional
creation, update and deletion of members by administrators.

TASK
Produce 5 test profiles: smoke, load, stress, spike, soak.
For each profile give: purpose, stages (duration + target VUs), a traffic mix
(operationId -> percentage, summing to 100), thresholds
(p95 latency in ms, max error rate), and a justification for each parameter.
Keep soak under 10 minutes for this lab environment.

JSON SCHEMA
{
  "profiles": [
    {
      "name": "smoke|load|stress|spike|soak",
      "purpose": "string",
      "stages": [{"duration": "30s", "target": 10, "justification": "string"}],
      "traffic_mix": [{"operationId": "string", "percent": 0, "justification": "string"}],
      "thresholds": {"http_req_duration_p95_ms": 0, "http_req_failed_rate": 0.0, "justification": "string"}
    }
  ]
}
