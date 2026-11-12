
package com.example.entities;

import java.time.LocalDate;

import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

@Entity
@DiscriminatorValue("ENS")
@Getter
@Setter
@NoArgsConstructor
public class EnseignantChercheur extends Member {

	private String grade;
	private String etablissement;

	public EnseignantChercheur(Long id, String cin, String nom, String prenom, String email, String cv,
			LocalDate dateNaissance, byte[] photo, String grade, String etablissement) {

		super(id, cin, nom, cv, prenom, email, dateNaissance, photo);

		this.grade = grade;
		this.etablissement = etablissement;
	}

}
