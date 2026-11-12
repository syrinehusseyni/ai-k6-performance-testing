package com.example.DAO;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import com.example.entities.EnseignantChercheur;
import com.example.entities.Etudiant;

public interface EtudiantRepository extends JpaRepository<Etudiant, Long> {

	List<Etudiant> findByDiplome(String diplome);

	List<Etudiant> findByDiplomeOrderByDateInscriptionDesc(String diplome);

	boolean existsByCin(String cin);

	List<Etudiant> findByEncadrant(EnseignantChercheur encadrant);

	@Query("SELECT e FROM Etudiant e WHERE e.encadrant.id = :id")
	List<Etudiant> findEtudiantsByEncadrantId(@Param("id") Long id);

}