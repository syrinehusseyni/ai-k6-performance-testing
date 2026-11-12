package com.example.entities;

import java.time.LocalDate;
import java.util.Date;

import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.JoinColumn;

@Entity
@DiscriminatorValue("ETU")
@Data
@NoArgsConstructor
public class Etudiant extends Member {

	private Date dateInscription;

	private String sujet;

	private String diplome;

	@ManyToOne
	@JoinColumn(name = "encadrant_id")
	private EnseignantChercheur encadrant;

	@Builder

	public Etudiant(Long id, String cin, String nom, String prenom, String email, LocalDate dateNaissance, byte[] photo,

			Date dateInscription, String sujet, String diplome, String cv, EnseignantChercheur encadrant) {

		super(id, cin, nom, cv, prenom, email, dateNaissance, photo);
		this.dateInscription = dateInscription;
		this.sujet = sujet;
		this.diplome = diplome;
		this.encadrant = encadrant;
	}

}
