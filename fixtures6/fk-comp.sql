USE `synthetic`;
CREATE TABLE `p` (`a` varchar(50) COLLATE utf8mb4_general_ci, `b` varchar(50) COLLATE utf8mb4_general_ci, PRIMARY KEY (`a`,`b`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
CREATE TABLE `c` (`id` int, `a` varchar(50) COLLATE utf8mb4_general_ci, `b` varchar(50) COLLATE utf8mb4_general_ci, CONSTRAINT `fk` FOREIGN KEY (`a`,`b`) REFERENCES `p` (`a`,`b`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `p` VALUES ('alpha','one'),('beta','two');
INSERT INTO `c` VALUES (1,'ALPHA','One'),(2,'beta',NULL),(3,NULL,'two');
