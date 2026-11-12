package com.example;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

import com.example.DAO.EnseignantChercheurRepository;
import com.example.DAO.EtudiantRepository;
import com.example.entities.EnseignantChercheur;
import com.example.entities.Etudiant;

import lombok.AllArgsConstructor;

@Component
@AllArgsConstructor
@ConditionalOnProperty(name = "app.seed.enabled", havingValue = "true")
public class DataSeeder implements CommandLineRunner {

	private final EnseignantChercheurRepository ensRepo;
	private final EtudiantRepository etuRepo;

	@Override
	public void run(String... args) {
		if (ensRepo.count() > 0) {
			System.out.println("[SEED] Data already present, skipping.");
			return;
		}

		System.out.println("[SEED] Inserting 500 teachers and 5000 students...");

		List<EnseignantChercheur> ens = new ArrayList<>();
		for (int i = 0; i < 500; i++) {
			ens.add(new EnseignantChercheur(null, String.format("E%07d", i), "NomEns" + i, "PrenomEns" + i,
					"ens" + i + "@lab.tn", "CV enseignant " + i, LocalDate.of(1975, 1, 1).plusDays(i), null,
					i % 3 == 0 ? "Professeur" : "Maitre-assistant", "ENIS"));
		}
		ens = ensRepo.saveAll(ens);

		List<Etudiant> etu = new ArrayList<>();
		for (int i = 0; i < 5000; i++) {
			etu.add(Etudiant.builder().cin(String.format("S%07d", i)).nom("NomEtu" + i).prenom("PrenomEtu" + i)
					.email("etu" + i + "@lab.tn").cv("CV etudiant " + i)
					.dateNaissance(LocalDate.of(2000, 1, 1).plusDays(i % 1000)).dateInscription(new Date())
					.sujet("Sujet " + i).diplome(i % 2 == 0 ? "Master" : "Doctorat")
					.encadrant(ens.get(i % ens.size())).build());
		}
		etuRepo.saveAll(etu);

		System.out.println("[SEED] Done.");
	}
}